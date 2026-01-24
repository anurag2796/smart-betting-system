"""
Upcoming Fixtures Ingestion Service

Fetches upcoming matches (next 7 days) from API-Football for all 6 leagues.
This provides the fixtures that will have live odds and can be bet on.
"""

import asyncio
import httpx
import os
from datetime import datetime, timedelta
from sqlalchemy import select
from backend.database import AsyncSessionLocal, Match, Team
from backend.services.league_mapper import normalize_team_name
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# API Configuration
API_FOOTBALL_KEY = os.getenv('API_FOOTBALL_KEY')
if not API_FOOTBALL_KEY:
    try:
        from dotenv import load_dotenv
        load_dotenv()
        API_FOOTBALL_KEY = os.getenv('API_FOOTBALL_KEY')
    except ImportError:
        pass

API_BASE = "https://v3.football.api-sports.io"

# League configurations
LEAGUES = {
    39: {'name': 'Premier League', 'flag': '🏴󠁧󠁢󠁥󠁮󠁧󠁿'},
    140: {'name': 'La Liga', 'flag': '🇪🇸'},
    78: {'name': 'Bundesliga', 'flag': '🇩🇪'},
    135: {'name': 'Serie A', 'flag': '🇮🇹'},
    61: {'name': 'Ligue 1', 'flag': '🇫🇷'},
    2: {'name': 'UEFA Champions League', 'flag': '🌍'}
}


async def get_or_create_team(db, team_name: str):
    """Get or create a team in the database"""
    normalized_name = normalize_team_name(team_name)
    
    result = await db.execute(select(Team).where(Team.name == normalized_name))
    team = result.scalars().first()
    
    if not team:
        team = Team(name=normalized_name)
        db.add(team)
        await db.flush()
        logger.debug(f"Created new team: {normalized_name}")
    
    return team


async def fetch_upcoming_fixtures_for_league(league_id: int, league_name: str, days: int = 7):
    """Fetch upcoming fixtures for a specific league"""
    
    if not API_FOOTBALL_KEY:
        logger.error("❌ API_FOOTBALL_KEY not configured!")
        return 0
    
    # Calculate date range - use timezone-aware datetime
    from datetime import timezone
    today = datetime.now(timezone.utc).date()
    end_date = today + timedelta(days=days)
    
    url = f"{API_BASE}/fixtures"
    headers = {'x-apisports-key': API_FOOTBALL_KEY}
    params = {
        'league': league_id,
        'from': str(today),
        'to': str(end_date)
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params, timeout=30.0)
            response.raise_for_status()
            data = response.json()
        
        if not data.get('response'):
            logger.info(f"No upcoming fixtures for {league_name}")
            return 0
        
        fixtures_data = data['response']
        stored_count = 0
        
        async with AsyncSessionLocal() as db:
            for fixture_data in fixtures_data:
                try:
                    fixture = fixture_data['fixture']
                    teams = fixture_data['teams']
                    
                    # Parse date (remove timezone for compatibility)
                    match_date = datetime.fromisoformat(fixture['date'].replace('Z', '+00:00'))
                    match_date = match_date.replace(tzinfo=None)
                    
                    # Get or create teams
                    home_team = await get_or_create_team(db, teams['home']['name'])
                    away_team = await get_or_create_team(db, teams['away']['name'])
                    
                    # Check if match already exists
                    result = await db.execute(
                        select(Match).where(
                            Match.home_team_id == home_team.id,
                            Match.away_team_id == away_team.id,
                            Match.date == match_date,
                            Match.league_id == league_id
                        )
                    )
                    existing_match = result.scalars().first()
                    
                    if existing_match:
                        continue  # Skip if already in database
                    
                    # Create new upcoming match
                    match = Match(
                        date=match_date,
                        league_id=league_id,
                        home_team_id=home_team.id,
                        away_team_id=away_team.id,
                        home_score=None,  # Not played yet
                        away_score=None,
                        full_time_result=None
                    )
                    db.add(match)
                    await db.flush()
                    stored_count += 1
                    
                except Exception as e:
                    logger.warning(f"Error processing fixture: {e}")
                    continue
            
            await db.commit()
            logger.info(f"   ✅ {league_name}: {stored_count} new upcoming fixtures")
            return stored_count
            
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP Error for {league_name}: {e.response.status_code}")
        return 0
    except Exception as e:
        logger.error(f"❌ Error fetching {league_name}: {e}")
        return 0


async def fetch_all_upcoming_fixtures(days: int = 7):
    """Fetch upcoming fixtures for all leagues"""
    print("\n" + "="*70)
    print("🔮 UPCOMING FIXTURES INGESTION")
    print(f"   Fetching next {days} days for all leagues")
    print("="*70 + "\n")
    
    total_fixtures = 0
    
    for league_id, league_info in LEAGUES.items():
        league_name = f"{league_info['flag']} {league_info['name']}"
        print(f"📊 {league_name}...")
        
        count = await fetch_upcoming_fixtures_for_league(league_id, league_name, days)
        total_fixtures += count
        
        # Rate limiting - 3s between requests
        await asyncio.sleep(3)
    
    print("\n" + "="*70)
    print(f"✅ INGESTION COMPLETE")
    print(f"   Total new fixtures: {total_fixtures}")
    print(f"   Leagues processed: {len(LEAGUES)}")
    print("="*70 + "\n")
    
    return total_fixtures


if __name__ == "__main__":
    asyncio.run(fetch_all_upcoming_fixtures(days=7))

"""
Complete Multi-League Data Ingestion Script

Fetches data from 6 European leagues and stores in database with proper league_id tracking.
"""

import asyncio
import httpx
from datetime import datetime
from sqlalchemy import select
from backend.database import AsyncSessionLocal, Match, Team, Odds
from backend.services.league_mapper import normalize_team_name
import logging
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load API key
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
    'premier_league': {'id': 39, 'name': 'Premier League', 'country': 'England'},
    'la_liga': {'id': 140, 'name': 'La Liga', 'country': 'Spain'},
    'bundesliga': {'id': 78, 'name': 'Bundesliga', 'country': 'Germany'},
    'serie_a': {'id': 135, 'name': 'Serie A', 'country': 'Italy'},
    'ligue_1': {'id': 61, 'name': 'Ligue 1', 'country': 'France'},
    'champions_league': {'id': 2, 'name': 'UEFA Champions League', 'country': 'Europe'}
}


async def get_or_create_team(db, team_name: str):
    """Get or create a team in the database"""
    # Normalize the team name
    normalized_name = normalize_team_name(team_name)
    
    # Check if team exists
    result = await db.execute(select(Team).where(Team.name == normalized_name))
    team = result.scalars().first()
    
    if not team:
        team = Team(name=normalized_name)
        db.add(team)
        await db.flush()
        logger.debug(f"Created new team: {normalized_name}")
    
    return team


async def fetch_and_store_league_matches(league_id: int, league_name: str, season: int = 2024):
    """Fetch matches for a league and store in database"""
    
    if not API_FOOTBALL_KEY:
        logger.error("❌ API_FOOTBALL_KEY not configured!")
        return 0
    
    url = f"{API_BASE}/fixtures"
    headers = {'x-apisports-key': API_FOOTBALL_KEY}
    params = {'league': league_id, 'season': season}
    
    try:
        # Fetch data from API
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params, timeout=30.0)
            response.raise_for_status()
            data = response.json()
        
        if not data.get('response'):
            logger.warning(f"No matches found for {league_name} season {season}")
            return 0
        
        matches_data = data['response']
        stored_count = 0
        
        # Store in database
        async with AsyncSessionLocal() as db:
            for match_data in matches_data:
                try:
                    # Extract match info
                    fixture = match_data['fixture']
                    teams = match_data['teams']
                    goals = match_data['goals']
                    score = match_data['score']
                    
                    # Parse date and convert to naive datetime (remove timezone info)
                    match_date = datetime.fromisoformat(fixture['date'].replace('Z', '+00:00'))
                    match_date = match_date.replace(tzinfo=None)  # Convert to naive datetime
                    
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
                        continue  # Skip duplicates
                    
                    # Determine result
                    full_time_result = None
                    if goals['home'] is not None and goals['away'] is not None:
                        if goals['home'] > goals['away']:
                            full_time_result = 'H'
                        elif goals['home'] < goals['away']:
                            full_time_result = 'A'
                        else:
                            full_time_result = 'D'
                    
                    # Create match
                    match = Match(
                        date=match_date,
                        league_id=league_id,
                        home_team_id=home_team.id,
                        away_team_id=away_team.id,
                        home_score=goals['home'],
                        away_score=goals['away'],
                        full_time_result=full_time_result
                    )
                    db.add(match)
                    await db.flush()
                    
                    # Add odds if available from bookmakers
                    if 'odds' in match_data and match_data['odds']:
                        # API-Football provides odds data, but it's complex
                        # For now, skip odds - we'll use Odds API for live odds
                        pass
                    
                    stored_count += 1
                    
                except Exception as e:
                    logger.warning(f"Error processing match: {e}")
                    continue
            
            await db.commit()
            logger.info(f"   ✅ Stored {stored_count} new matches for {league_name}")
            return stored_count
            
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP Error fetching {league_name}: {e.response.status_code}")
        logger.error(f"Response: {e.response.text}")
        return 0
    except Exception as e:
        logger.error(f"❌ Error fetching {league_name}: {e}")
        return 0


async def main():
    """Run multi-league ingestion"""
    print("\n" + "="*70)
    print("🌍 MULTI-LEAGUE DATA INGESTION")
    print("="*70)
    
    # Use 2023 season (2023/2024) which has complete data
    # 2024 season (2024/2025) is ongoing and API-Football might not return finished matches
    seasons = [2023]  # Can add [2022, 2021] later for more historical data
    
    total_matches = 0
    
    for league_key, league_config in LEAGUES.items():
        league_name = league_config['name']
        league_id = league_config['id']
        
        print(f"\n📊 Processing: {league_name} ({league_config['country']})")
        
        for season in seasons:
            print(f"   Season {season}/{season+1}...")
            
            count = await fetch_and_store_league_matches(league_id, league_name, season)
            total_matches += count
            
            # Rate limiting - be respectful of API limits
            await asyncio.sleep(3)
    
    print("\n" + "="*70)
    print(f"✅ INGESTION COMPLETE")
    print(f"   Total new matches stored: {total_matches}")
    print(f"   Leagues processed: {len(LEAGUES)}")
    print("="*70 + "\n")
    
    return total_matches


if __name__ == "__main__":
    asyncio.run(main())

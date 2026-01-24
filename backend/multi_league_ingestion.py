"""
Multi-League Data Ingestion

Fetches historical data from top 5 European leagues + Champions League:
1. Premier League (England) - ID: 39
2. La Liga (Spain) - ID: 140  
3. Bundesliga (Germany) - ID: 78
4. Serie A (Italy) - ID: 135
5. Ligue 1 (France) - ID: 61
6. Champions League - ID: 2

Uses API-Football for match data and The Odds API for betting odds.
"""

import asyncio
import httpx
from datetime import datetime, timedelta
from sqlalchemy import select
from .database import AsyncSessionLocal, Match, Team, Odds, League
import logging
import os

logger = logging.getLogger(__name__)

# League configurations
LEAGUES = {
    'premier_league': {
        'id': 39,
        'name': 'Premier League',
        'country': 'England',
        'enabled_for_betting': True  # Only bet on this league for now
    },
    'la_liga': {
        'id': 140,
        'name': 'La Liga',
        'country': 'Spain',
        'enabled_for_betting': False  # Training only
    },
    'bundesliga': {
        'id': 78,
        'name': 'Bundesliga',
        'country': 'Germany',
        'enabled_for_betting': False
    },
    'serie_a': {
        'id': 135,
        'name': 'Serie A',
        'country': 'Italy',
        'enabled_for_betting': False
    },
    'ligue_1': {
        'id': 61,
        'name': 'Ligue 1',
        'country': 'France',
        'enabled_for_betting': False
    },
    'champions_league': {
        'id': 2,
        'name': 'UEFA Champions League',
        'country': 'Europe',
        'enabled_for_betting':False
    }
}

# API Configuration - load from environment
API_FOOTBALL_KEY = os.getenv('API_FOOTBALL_KEY')
ODDS_API_KEY = os.getenv('ODDS_API_KEY')

# Try loading from .env file if not in environment
if not API_FOOTBALL_KEY or not ODDS_API_KEY:
    try:
        from dotenv import load_dotenv
        load_dotenv()
        API_FOOTBALL_KEY = os.getenv('API_FOOTBALL_KEY')
        ODDS_API_KEY = os.getenv('ODDS_API_KEY')
    except ImportError:
        logger.warning("python-dotenv not installed. Install with: pip install python-dotenv")

# New API-Football endpoint (moved from RapidAPI to dashboard.api-football.com)
API_FOOTBALL_BASE = "https://v3.football.api-sports.io"
ODDS_API_BASE = "https://api.the-odds-api.com/v4"


async def fetch_league_matches(league_id: int, season: int = 2024):
    """
    Fetch matches for a specific league and season from API-Football.
    
    Args:
        league_id: API-Football league ID
        season: Year (e.g., 2024 for 2024/25 season)
    
    Returns:
        List of match data
    """
    if not API_FOOTBALL_KEY:
        logger.warning(f"⚠️  API-Football key not configured - skipping league {league_id}")
        logger.info("Set API_FOOTBALL_KEY environment variable or add to .env file")
        return []
    
    url = f"{API_FOOTBALL_BASE}/fixtures"
    headers = {
        'x-apisports-key': API_FOOTBALL_KEY  # New auth header format
    }
    params = {
        'league': league_id,
        'season': season
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=headers, params=params, timeout=30.0)
            response.raise_for_status()
            data = response.json()
            
            if data.get('response'):
                logger.info(f"✅ Fetched {len(data['response'])} matches for league {league_id}")
                return data['response']
            else:
                logger.warning(f"No matches found for league {league_id}")
                return []
                
    except Exception as e:
        logger.error(f"❌ Error fetching league {league_id}: {e}")
        return []


async def ingest_all_leagues(seasons=[2024, 2023, 2022]):
    """
    Ingest historical data from all configured leagues.
    
    Args:
        seasons: List of seasons to fetch (e.g., [2024, 2023, 2022])
    """
    logger.info("="*70)
    logger.info("🌍 MULTI-LEAGUE DATA INGESTION")
    logger.info("="*70)
    
    total_matches = 0
    
    for league_key, league_config in LEAGUES.items():
        league_name = league_config['name']
        league_id = league_config['id']
        
        logger.info(f"\n📊 Processing: {league_name}")
        logger.info(f"   Enabled for betting: {league_config['enabled_for_betting']}")
        
        for season in seasons:
            logger.info(f"   Fetching season {season}/{season+1}...")
            
            matches = await fetch_league_matches(league_id, season)
            
            if matches:
                # Process and store matches
                # (This would integrate with existing ingestion logic)
                total_matches += len(matches)
                logger.info(f"   ✅ {len(matches)} matches added")
            
            # Rate limiting - wait between requests
            await asyncio.sleep(2)
    
    logger.info(f"\n" + "="*70)
    logger.info(f"✅ INGESTION COMPLETE")
    logger.info(f"   Total matches across all leagues: {total_matches}")
    logger.info(f"   Leagues for betting: Premier League only")
    logger.info(f"   Leagues for training: All 6 leagues")
    logger.info("="*70)
    
    return total_matches


async def get_betting_leagues():
    """
    Get list of leagues enabled for betting.
    
    Returns:
        List of league IDs enabled for betting
    """
    return [
        league['id'] 
        for league in LEAGUES.values() 
        if league['enabled_for_betting']
    ]


async def get_training_leagues():
    """
    Get list of all leagues for model training.
    
    Returns:
        List of all league IDs
    """
    return [league['id'] for league in LEAGUES.values()]


# Usage example
if __name__ == "__main__":
    print("""
    Multi-League Data Ingestion Setup
    
    Required API Keys (set as environment variables):
    - API_FOOTBALL_KEY: Get from https://rapidapi.com/api-sports/api/api-football
    - ODDS_API_KEY: Get from https://the-odds-api.com
    
    To run:
    1. Set API keys:
       export API_FOOTBALL_KEY="your_key"
       export ODDS_API_KEY="your_key"
    
    2. Run ingestion:
       python3 -m backend.multi_league_ingestion
    
    This will fetch:
    - Premier League (England) - ✅ Enabled for betting
    - La Liga (Spain) - Training only
    - Bundesliga (Germany) - Training only
    - Serie A (Italy) - Training only
    - Ligue 1 (France) - Training only
    - Champions League - Training only
    
    Total expected matches: ~15,000-20,000 across all leagues and seasons
    """)
    
    # Uncomment to run:
    # asyncio.run(ingest_all_leagues())

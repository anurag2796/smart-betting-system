"""
Multi-League Monitoring Dashboard Endpoint

Provides league-specific statistics and API quota monitoring.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from backend.database import get_db, Match
import os

router = APIRouter()

LEAGUES = {
    39: 'Premier League',
    140: 'La Liga',
    78: 'Bundesliga',
    135: 'Serie A',
    61: 'Ligue 1',
    2: 'Champions League'
}

@router.get("/stats/multi-league")
async def get_multi_league_stats(db: AsyncSession = Depends(get_db)):
    """
    Get statistics broken down by league.
    """
    # Count matches by league
   result = await db.execute(
        select(Match.league_id, func.count(Match.id).label('count'))
        .group_by(Match.league_id)
    )
    
    league_data =[]
    for league_id, count in result.all():
        league_data.append({
            'league_id': league_id,
            'league_name': LEAGUES.get(league_id, 'Unknown'),
            'match_count': count
        })
    
    # API quota info (from environment or cached values)
    api_status = {
        'api_football': {
            'quota': '100 requests/day',
            'status': 'active',
            'endpoint': 'https://v3.football.api-sports.io'
        },
        'odds_api': {
            'quota': os.getenv('ODDS_API_REMAINING', 'Unknown'),
            'status': 'active',
            'endpoint': 'https://api.the-odds-api.com/v4'
        }
    }
    
    return {
        'leagues': league_data,
        'api_status': api_status,
        'total_matches': sum(item['match_count'] for item in league_data)
    }

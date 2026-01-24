"""
Clean up bogus matches (those without league_id)
"""

import asyncio
from backend.database import AsyncSessionLocal, Match, Odds
from sqlalchemy import select, delete

async def cleanup_bogus_data():
    async with AsyncSessionLocal() as db:
        # First, find matches without league_id
        result = await db.execute(
            select(Match.id).where(Match.league_id.is_(None))
        )
        match_ids = [row[0] for row in result.all()]
        
        print(f'Found {len(match_ids)} matches without league_id')
        
        if match_ids:
            # Delete odds for these matches
            result = await db.execute(
                delete(Odds).where(Odds.match_id.in_(match_ids))
            )
            print(f'Deleted {result.rowcount} odds records')
            
            # Now delete the matches
            result = await db.execute(
                delete(Match).where(Match.id.in_(match_ids))
            )
            print(f'Deleted {result.rowcount} matches')
            
            await db.commit()
            print('✅ Cleanup complete!')
        else:
            print('No bogus matches found')

asyncio.run(cleanup_bogus_data())


"""
Backfill Player Ratings.
Uses FotMob Scraper to fetch real player ratings for matches since Aug 2024.
Overwrites existing (simulated) ratings.
"""
import asyncio
import time
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from backend.database import AsyncSessionLocal, Match
from backend.features.player_ratings import PlayerRatingService
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def backfill_ratings():
    logger.info("🚀 Starting Player Ratings Backfill (Scraping Mode)...")
    
    service = PlayerRatingService()
    
    # Pre-fetch schedules for relevant seasons
    # Current date is Dec 2025. 
    # Season 25/26 is current.
    # Season 24/25 is previous.
    logger.info("🌍 Pre-fetching FotMob schedules...")
    service.scraper.fetch_season_matches("2025/2026")
    service.scraper.fetch_season_matches("2024/2025")
    
    async with AsyncSessionLocal() as session:
        # Fetch matches since Aug 2024
        stmt = (
            select(Match)
            .options(selectinload(Match.home_team), selectinload(Match.away_team))
            .where(Match.date >= datetime(2024, 8, 1))
            .order_by(Match.date.desc())
        )
        
        result = await session.execute(stmt)
        matches = result.scalars().all()
        
        logger.info(f"Found {len(matches)} matches to process (since Aug 2024).")
        
        updated_count = 0
        skipped_count = 0
        
        for match in matches:
            # We want to overwrite, so don't check for None.
            # But maybe we check if it was already "real"? 
            # Hard to tell. We'll just overwrite.
            
            h_name = match.home_team.name
            a_name = match.away_team.name
            
            # Simple heuristic goal parsing
            try:
                if '-' in match.result:
                    parts = match.result.split('-')
                    h_goals = int(parts[0])
                    a_goals = int(parts[1])
                else:
                    h_goals = 0
                    a_goals = 0
            except:
                h_goals = 0
                a_goals = 0

            # Get ratings (Scraper priority)
            ratings = service.get_ratings_for_match(
                h_name, a_name,
                h_goals, a_goals,
                match.date
            )
            
            # Check if meaningful change (heuristic: simulated data usually has home_gk around 6.0-7.0)
            # Real data might vary more.
            # Just save it.
            
            match.home_avg_rating = ratings['home_avg_rating']
            match.away_avg_rating = ratings['away_avg_rating']
            match.home_top_player_rating = ratings['home_top_player_rating']
            match.away_top_player_rating = ratings['away_top_player_rating']
            match.home_gk_rating = ratings['home_gk_rating']
            match.away_gk_rating = ratings['away_gk_rating']
            
            updated_count += 1
            if updated_count % 10 == 0:
                logger.info(f"Updated {updated_count} matches...")
                await session.commit()
                time.sleep(1.0) # Rate limit
                
            time.sleep(0.5)
            
        await session.commit()
        logger.info(f"✅ Successfully backfilled {updated_count} matches.")

if __name__ == "__main__":
    asyncio.run(backfill_ratings())

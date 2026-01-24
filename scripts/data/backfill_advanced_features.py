
"""
Backfill Advanced Features (Ratings & Momentum).
Uses FotMob Scraper to fetch real player ratings and momentum (xT proxy) for matches.
Overwrites existing data.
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

async def backfill_features():
    logger.info("🚀 Starting Advanced Features Backfill (Ratings + Momentum)...")
    
    service = PlayerRatingService()
    
    # Pre-fetch schedules for relevant seasons
    logger.info("🌍 Pre-fetching FotMob schedules...")
    service.scraper.fetch_season_matches("2025/2026")
    service.scraper.fetch_season_matches("2024/2025") # Previous season
    service.scraper.fetch_season_matches("2023/2024") # One more back
    
    async with AsyncSessionLocal() as session:
        # Fetch matches since Aug 2023 (Last 2.5 seasons)
        stmt = (
            select(Match)
            .options(selectinload(Match.home_team), selectinload(Match.away_team))
            .where(Match.date >= datetime(2023, 8, 1))
            .order_by(Match.date.desc())
        )
        
        result = await session.execute(stmt)
        matches = result.scalars().all()
        
        logger.info(f"Found {len(matches)} matches to process (since Aug 2023).")
        
        updated_count = 0
        error_count = 0
        
        for match in matches:
            # We want to overwrite.
            # Parse goals
            try:
                if '-' in str(match.result):
                    parts = match.result.split('-')
                    h_goals = int(parts[0])
                    a_goals = int(parts[1])
                else:
                    h_goals = 0
                    a_goals = 0
            except:
                h_goals = 0
                a_goals = 0
            
            # Get features
            try:
                features = service.get_ratings_for_match(
                    match.home_team.name, 
                    match.away_team.name,
                    h_goals, 
                    a_goals,
                    match.date
                )
                
                # Update Match
                match.home_avg_rating = features.get('home_avg_rating')
                match.away_avg_rating = features.get('away_avg_rating')
                match.home_top_player_rating = features.get('home_top_player_rating')
                match.away_top_player_rating = features.get('away_top_player_rating')
                match.home_gk_rating = features.get('home_gk_rating')
                match.away_gk_rating = features.get('away_gk_rating')
                
                match.home_momentum_score = features.get('home_momentum_score')
                match.away_momentum_score = features.get('away_momentum_score')
                
                updated_count += 1
            
            except Exception as e:
                logger.error(f"Error processing match {match.id}: {e}")
                error_count += 1

            if updated_count % 10 == 0:
                logger.info(f"Updated {updated_count} matches...")
                await session.commit()
                time.sleep(1.0) # Rate limit
                
            time.sleep(0.5)
            
        await session.commit()
        logger.info(f"🎉 Backfill complete. Updated {updated_count} matches. Errors: {error_count}")

if __name__ == "__main__":
    asyncio.run(backfill_features())

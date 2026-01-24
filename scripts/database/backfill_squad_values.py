#!/usr/bin/env python3
"""
Backfill squad values for existing matches in database.

Uses the squad value tracker to populate market values and ages for all teams
in existing matches. Focuses on recent matches first (most relevant for training).
"""

import asyncio
from backend.database import AsyncSessionLocal, Match, Team
from backend.features.team_value import get_tracker
from sqlalchemy import select, update
from sqlalchemy.orm import joinedload
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def backfill_squad_values(limit: int = None, dry_run: bool = False):
    """
    Backfill squad values for matches without this data.
    
    Args:
        limit: Maximum number of matches to update (None = all)
        dry_run: If True, don't actually update database
    """
    tracker = get_tracker()
    
    async with AsyncSessionLocal() as session:
        # Get matches without squad values (recent first)
        query = (
            select(Match)
            .options(
                joinedload(Match.home_team),
                joinedload(Match.away_team)
            )
            .where(Match.home_squad_value.is_(None))
            .order_by(Match.date.desc())
        )
        
        if limit:
            query = query.limit(limit)
        
        result = await session.execute(query)
        matches = result.scalars().all()
        
        logger.info(f"Found {len(matches)} matches needing squad values")
        
        if dry_run:
            logger.info("Dry run - showing sample:")
        
        updated = 0
        failed = 0
        
        for i, match in enumerate(matches):
            if i % 100 == 0 and i > 0:
                logger.info(f"Processed {i}/{len(matches)} matches...")
            
            try:
                # Get team names
                home_team_name = match.home_team.name if match.home_team else None
                away_team_name = match.away_team.name if match.away_team else None
                
                if not home_team_name or not away_team_name:
                    logger.warning(f"Match {match.id}: Missing team names")
                    failed += 1
                    continue
                
                # Get squad values
                home_data = tracker.get_squad_value(home_team_name)
                away_data = tracker.get_squad_value(away_team_name)
                
                if not home_data or not away_data:
                    logger.warning(f"Match {match.id}: No data for {home_team_name} vs {away_team_name}")
                    failed += 1
                    continue
                
                home_value, home_age = home_data
                away_value, away_age = away_data
                
                if dry_run:
                    if i < 5:  # Show first 5
                        logger.info(
                            f"{match.date.strftime('%Y-%m-%d')}: "
                            f"{home_team_name} (€{home_value}M) vs "
                            f"{away_team_name} (€{away_value}M)"
                        )
                else:
                    # Update match
                    match.home_squad_value = home_value
                    match.away_squad_value = away_value
                    match.home_squad_avg_age = home_age
                    match.away_squad_avg_age = away_age
                    
                updated += 1
                
            except Exception as e:
                logger.error(f"Error processing match {match.id}: {e}")
                failed += 1
                continue
        
        if not dry_run:
            await session.commit()
            logger.info(f"✅ Database updated")
        
        logger.info(f"\n{'='*60}")
        logger.info(f"SUMMARY")
        logger.info(f"{'='*60}")
        logger.info(f"Total matches: {len(matches)}")
        logger.info(f"Successfully processed: {updated}")
        logger.info(f"Failed: {failed}")
        logger.info(f"{'='*60}")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Backfill squad values')
    parser.add_argument('--limit', type=int, help='Max matches to update')
    parser.add_argument('--dry-run', action='store_true', help='Test without updating')
    args = parser.parse_args()
    
    print("Squad Value Backfill Tool")
    print("="*60)
    
    if args.dry_run:
        print("⚠️  DRY RUN MODE - No database changes")
    
    print()
    asyncio.run(backfill_squad_values(
        limit=args.limit,
        dry_run=args.dry_run
    ))

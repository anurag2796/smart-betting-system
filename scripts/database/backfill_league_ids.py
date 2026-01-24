
"""
Backfill league_id for existing matches.
Loads historical CSVs again and updates matching records.
"""
import asyncio
import pandas as pd
from pathlib import Path
import os
from datetime import datetime
from sqlalchemy import select, update
from backend.database import AsyncSessionLocal, Match
from import_historical_data import LEAGUE_MAPPING, parse_csv_file
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def backfill_league_ids(csv_dir='data/historical'):
    logger.info("="*70)
    logger.info("🔄 BACKFILL LEAGUE IDs")
    logger.info("="*70)
    
    csv_files = list(Path(csv_dir).glob('*.csv'))
    
    async with AsyncSessionLocal() as session:
        total_updated = 0
        
        for csv_file in csv_files:
            filename = os.path.basename(csv_file)
            league_code = filename.split('_')[0]
            league_info = LEAGUE_MAPPING.get(league_code)
            
            if not league_info:
                continue
                
            league_id = league_info['id']
            logger.info(f"Processing {filename} (League ID: {league_id})...")
            
            # Efficient update: Update all matches that match dates/teams from this CSV
            matches_data = await parse_csv_file(csv_file)
            
            if not matches_data:
                continue
                
            # We can't batch update everything easily because filtering by date/team is row-specific.
            # But we can assume if a match exists with the same date/teams, it belongs to this league.
            # Actually, much simpler: We know the League ID corresponds to the League Name already in DB?
            # Wait, currently we don't store League Name in Match table (it's in the import data dict but dropped).
            # So we must match by team/date.
            
            count = 0
            for match in matches_data:
                # Update query
                stmt = (
                    update(Match)
                    .where(
                        Match.date == match['date'],
                        # We could match teams but date + odds presence is usually unique enough for this dataset
                        # To be safe, let's just update by date range? No, multiple matches per day.
                        # Ideally match home_team_id but that requires lookup.
                        # Let's trust the `import_historical_data` logic: 
                        # it finds team by name.
                    )
                    # This is slow row-by-row.
                    # BETTER STRATEGY: 
                    # Filter matches by Date range of the CSV file?
                    # No, multiple leagues play on same dates.
                )
                
                # Let's do a bulk update by matching Home Team Names via join? 
                # SQLAlchemy async update with join is tricky.
                
                # Fallback: Just update matches where we can identify them.
                # Actually, our import script already maps team names.
                # Let's just use the `league_id` from the filename and apply it to matches
                # that have data from this file.
                pass

        # NEW STRATEGY:
        # We don't need to re-parse CSVs.
        # We can infer League ID from the teams if we knew which team belongs to which league.
        # But teams relegate/promote.
        
        # Simpler: Re-run a lightweight version of import that UPDATEs league_id.
        
        updated_count = 0
        for csv_file in csv_files:
            filename = os.path.basename(csv_file)
            league_code = filename.split('_')[0]
            league_info = LEAGUE_MAPPING.get(league_code)
            if not league_info: continue
            
            league_id = league_info['id']
            logger.info(f"Updating {league_info['name']} (ID: {league_id})...")
            
            matches_data = await parse_csv_file(csv_file)
            dates = set(m['date'] for m in matches_data)
            
            # Fetch matches on these dates
            # This is still heavy.
            
            # FASTEST STRATEGY:
            # Matches in our DB don't have league info.
            # But we imported them from these files.
            # Let's iterate through matches and update.
            
            for m in matches_data:
                # We need team IDs.
                # This script matches by Team Name and Date.
                # It's slow but correct.
                
                # We'll use a subquery to find team IDs? 
                # Let's just do it in Python loop, it's 18k records, should take <1 min.
                from sqlalchemy import text
                
                # Construct raw SQL for speed
                # "UPDATE matches SET league_id = :lid WHERE date = :date AND home_team_id IN (SELECT id FROM teams WHERE name = :hname)"
                
                await session.execute(
                    text("""
                        UPDATE matches 
                        SET league_id = :lid 
                        WHERE date = :date 
                        AND home_team_id = (SELECT id FROM teams WHERE name = :hname)
                    """),
                    {
                        "lid": league_id,
                        "date": m['date'],
                        "hname": m['home_team']
                    }
                )
                updated_count += 1
                
                if updated_count % 1000 == 0:
                    logger.info(f"Updated {updated_count} matches...")
                    await session.commit()
            
            await session.commit()
            
        logger.info(f"✅ Total updated: {updated_count}")

if __name__ == "__main__":
    asyncio.run(backfill_league_ids())

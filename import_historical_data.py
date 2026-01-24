#!/usr/bin/env python3
"""
CSV Importer for Football-Data.co.uk files

Parses CSV files and imports into database with proper team matching,
odds extraction, and data validation.
"""

import asyncio
import pandas as pd
import os
from datetime import datetime
from pathlib import Path
import logging
from sqlalchemy import select
from backend.database import AsyncSessionLocal, Match, Team, Odds

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# League mapping from CSV codes to database IDs
LEAGUE_MAPPING = {
    'E0': {'name': 'Premier League', 'country': 'England', 'id': 39},
    'SP1': {'name': 'La Liga', 'country': 'Spain', 'id': 140},
    'D1': {'name': 'Bundesliga', 'country': 'Germany', 'id': 78},
    'I1': {'name': 'Serie A', 'country': 'Italy', 'id': 135},
    'F1': {'name': 'Ligue 1', 'country': 'France', 'id': 61}
}

async def get_or_create_team(session, team_name, country):
    """Get team from database or create if doesn't exist."""
    result = await session.execute(
        select(Team).where(Team.name == team_name)
    )
    team = result.scalars().first()
    
    if not team:
        team = Team(name=team_name)
        session.add(team)
        await session.flush()
        logger.debug(f"Created team: {team_name}")
    
    return team


async def parse_csv_file(filepath):
    """
    Parse a Football-Data.co.uk CSV file.
    
    Returns:
        List of match dictionaries ready for database insertion
    """
    try:
        # Read CSV
        df = pd.read_csv(filepath)
        
        # Extract league code from filename (e.g., E0_2324.csv -> E0)
        filename = os.path.basename(filepath)
        league_code = filename.split('_')[0]
        league_info = LEAGUE_MAPPING.get(league_code)
        
        if not league_info:
            logger.warning(f"Unknown league code: {league_code}")
            return []
        
        logger.info(f"📄 Parsing {filename}: {league_info['name']}")
        
        matches = []
        
        for idx, row in df.iterrows():
            try:
                # Parse date (format: DD/MM/YY or DD/MM/YYYY)
                date_str = str(row.get('Date', ''))
                if '/' in date_str:
                    parts = date_str.split('/')
                    if len(parts) == 3:
                        day, month, year = parts
                        if len(year) == 2:
                            year = '20' + year
                        match_date = datetime(int(year), int(month), int(day))
                    else:
                        continue
                else:
                    continue
                
                # Extract teams
                home_team = str(row.get('HomeTeam', '')).strip()
                away_team = str(row.get('AwayTeam', '')).strip()
                
                if not home_team or not away_team:
                    continue
                
                # Extract result
                result_code = str(row.get('FTR', '')).strip()  # H, D, or A
                if result_code not in ['H', 'D', 'A']:
                    result_code = None
                
                # Extract Referee
                referee = str(row.get('Referee', '')).strip()
                if not referee or referee == 'nan':
                    referee = None
                
                # Extract odds (Bet365 as primary, fallback to others)
                home_odds = row.get('B365H') or row.get('BWH') or row.get('PSH')
                draw_odds = row.get('B365D') or row.get('BWD') or row.get('PSD')
                away_odds = row.get('B365A') or row.get('BWA') or row.get('PSA')
                
                # Validate odds
                try:
                    home_odds = float(home_odds) if pd.notna(home_odds) else None
                    draw_odds = float(draw_odds) if pd.notna(draw_odds) else None
                    away_odds = float(away_odds) if pd.notna(away_odds) else None
                except:
                    home_odds = draw_odds = away_odds = None
                
                # Skip if no odds
                if not all([home_odds, draw_odds, away_odds]):
                    continue
                
                # Build match dict
                match_data = {
                    'home_team': home_team,
                    'away_team': away_team,
                    'date': match_date,
                    'result': result_code,
                    'referee': referee,
                    'league': league_info['name'],
                    'league_id': league_info['id'],
                    'country': league_info['country'],
                    'odds': {
                        'home': home_odds,
                        'draw': draw_odds,
                        'away': away_odds
                    }
                }
                
                matches.append(match_data)
                
            except Exception as e:
                logger.debug(f"Error parsing row {idx}: {e}")
                continue
        
        logger.info(f"✅ Parsed {len(matches)} matches from {filename}")
        return matches
        
    except Exception as e:
        logger.error(f"❌ Error parsing {filepath}: {e}")
        return []


async def import_matches(matches_data):
    """Import matches into database."""
    async with AsyncSessionLocal() as session:
        imported = 0
        skipped = 0
        
        for match in matches_data:
            try:
                # Get or create teams
                home_team = await get_or_create_team(
                    session, 
                    match['home_team'], 
                    match['country']
                )
                away_team = await get_or_create_team(
                    session, 
                    match['away_team'], 
                    match['country']
                )
                
                # Check if match already exists
                result = await session.execute(
                    select(Match).where(
                        Match.home_team_id == home_team.id,
                        Match.away_team_id == away_team.id,
                        Match.date == match['date']
                    )
                )
                existing = result.scalars().first()
                
                if existing:
                    skipped += 1
                    continue
                
                # Create match
                new_match = Match(
                    home_team_id=home_team.id,
                    away_team_id=away_team.id,
                    date=match['date'],
                    full_time_result=match['result'],
                    referee=match['referee'],
                    league_id=match['league_id'],
                    # Set default stats (can be updated later)
                    home_recent_points=0,
                    away_recent_points=0,
                    home_goals_scored=0,
                    home_goals_conceded=0,
                    away_goals_scored=0,
                    away_goals_conceded=0,
                    home_attack_strength=1.0,
                    away_attack_strength=1.0
                )
                session.add(new_match)
                await session.flush()
                
                # Create odds
                new_odds = Odds(
                    match_id=new_match.id,
                    home_win=match['odds']['home'],
                    draw=match['odds']['draw'],
                    away_win=match['odds']['away']
                )
                session.add(new_odds)
                
                imported += 1
                
            except Exception as e:
                logger.error(f"Error importing match: {e}")
                continue
        
        await session.commit()
        
        logger.info(f"✅ Imported {imported} new matches")
        logger.info(f"⏭️  Skipped {skipped} existing matches")
        
        return imported, skipped


async def import_all_csvs(csv_dir='data/historical'):
    """Import all CSV files from directory."""
    logger.info("="*70)
    logger.info("📊 CSV IMPORTER - Football-Data.co.uk")
    logger.info("="*70)
    
    # Find all CSV files
    csv_files = list(Path(csv_dir).glob('*.csv'))
    
    if not csv_files:
        logger.error(f"❌ No CSV files found in {csv_dir}")
        logger.info(f"💡 Run download_historical_data.py first!")
        return
    
    logger.info(f"Found {len(csv_files)} CSV files\n")
    
    total_imported = 0
    total_skipped = 0
    
    for csv_file in csv_files:
        # Parse CSV
        matches_data = await parse_csv_file(csv_file)
        
        if matches_data:
            # Import to database
            imported, skipped = await import_matches(matches_data)
            total_imported += imported
            total_skipped += skipped
    
    logger.info(f"\n" + "="*70)
    logger.info(f"✅ IMPORT COMPLETE")
    logger.info(f"   Total new matches: {total_imported}")
    logger.info(f"   Total skipped (duplicates): {total_skipped}")
    logger.info("="*70)


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║           CSV Importer - Football-Data.co.uk            ║
    ║                                                          ║
    ║  Imports historical data into your database              ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
    
    This will import CSV files from data/historical/ into your database.
    
    Expected: ~10,000 matches with odds
    Estimated time: 3-5 minutes
    
    """)
    
    input("Press Enter to start import...")
    
    asyncio.run(import_all_csvs())
    
    print("\n✅ Done! Check your database for new matches")
    print("\nNext step: Retrain model with expanded data")

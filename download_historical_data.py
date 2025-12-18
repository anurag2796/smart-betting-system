#!/usr/bin/env python3
"""
Football-Data.co.uk CSV Downloader

Downloads historical match data with betting odds for top European leagues.
100% FREE - No API keys needed!

Leagues covered:
- Premier League (England)
- La Liga (Spain)  
- Bundesliga (Germany)
- Serie A (Italy)
- Ligue 1 (France)

Data includes:
- Match results
- Betting odds from multiple bookmakers (Bet365, William Hill, etc.)
- Team statistics
"""

import requests
import os
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Base URL for Football-Data.co.uk
BASE_URL = "https://www.football-data.co.uk"

# League configurations
LEAGUES = {
    'premier_league': {
        'code': 'E0',  # England Premier League
        'name': 'Premier League',
        'country': 'england'
    },
    'la_liga': {
        'code': 'SP1',  # Spain La Liga
        'name': 'La Liga',
        'country': 'spain'
    },
    'bundesliga': {
        'code': 'D1',  # Germany Bundesliga
        'name': 'Bundesliga',
        'country': 'germany'
    },
    'serie_a': {
        'code': 'I1',  # Italy Serie A
        'name': 'Serie A',
        'country': 'italy'
    },
    'ligue_1': {
        'code': 'F1',  # France Ligue 1
        'name': 'Ligue 1',
        'country': 'france'
    }
}

# Seasons to download (last 5 years)
SEASONS = ['2425", "2324", "2223", "2122", "2021", "1920", "1819", "1718", "1617", "1516']  # 2024/25, 2023/24, etc.

def download_csv(league_code, season, output_dir='data/historical'):
    """
    Download CSV file for a specific league and season.
    
    Args:
        league_code: League code (e.g., 'E0' for Premier League)
        season: Season code (e.g., '2324' for 2023/24)
        output_dir: Directory to save CSVs
    
    Returns:
        Path to downloaded file or None if download failed
    """
    # Construct URL
    # Format: https://www.football-data.co.uk/mmz4281/2324/E0.csv
    url = f"{BASE_URL}/mmz4281/{season}/{league_code}.csv"
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Output filename
    filename = f"{league_code}_{season}.csv"
    filepath = os.path.join(output_dir, filename)
    
    # Skip if already downloaded
    if os.path.exists(filepath):
        logger.info(f"✅ Already have: {filename}")
        return filepath
    
    try:
        logger.info(f"📥 Downloading: {filename} from {url}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # Save CSV
        with open(filepath, 'wb') as f:
            f.write(response.content)
        
        logger.info(f"✅ Downloaded: {filename} ({len(response.content)} bytes)")
        return filepath
        
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404:
            logger.warning(f"⚠️ Not available: {filename} (season may not be complete)")
        else:
            logger.error(f"❌ Error downloading {filename}: {e}")
        return None
    except Exception as e:
        logger.error(f"❌ Error downloading {filename}: {e}")
        return None


def download_all_leagues(seasons=SEASONS):
    """
    Download CSV files for all leagues and seasons.
    
    Args:
        seasons: List of season codes to download
    
    Returns:
        List of downloaded file paths
    """
    logger.info("="*70)
    logger.info("📊 FOOTBALL-DATA.CO.UK CSV DOWNLOADER")
    logger.info("="*70)
    logger.info(f"Downloading {len(LEAGUES)} leagues × {len(seasons)} seasons")
    logger.info(f"Expected: ~{len(LEAGUES) * len(seasons)} CSV files\n")
    
    downloaded_files = []
    
    for league_key, league_config in LEAGUES.items():
        league_name = league_config['name']
        league_code = league_config['code']
        
        logger.info(f"\n🏆 {league_name} ({league_code})")
        
        for season in seasons:
            filepath = download_csv(league_code, season)
            if filepath:
                downloaded_files.append(filepath)
    
    logger.info(f"\n" + "="*70)
    logger.info(f"✅ DOWNLOAD COMPLETE")
    logger.info(f"   Files downloaded: {len(downloaded_files)}")
    logger.info(f"   Location: data/historical/")
    logger.info("="*70)
    
    return downloaded_files


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║     Football-Data.co.uk CSV Downloader                  ║
    ║                                                          ║
    ║  100% FREE - No API keys needed!                         ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
    
    This will download historical match data with betting odds for:
    - Premier League
    - La Liga
    - Bundesliga
    - Serie A
    - Ligue 1
    
    Seasons: 2020/21 to 2024/25
    Expected matches: ~10,000
    Expected download time: 2-3 minutes
    
    """)
    
    input("Press Enter to start download...")
    
    downloaded_files = download_all_leagues()
    
    print(f"\n✅ Done! Downloaded {len(downloaded_files)} files")
    print(f"📁 Location: data/historical/")
    print(f"\nNext step: Run csv_importer.py to import into database")

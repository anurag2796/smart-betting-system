
from backend.features.fotmob_scraper import scraper
from datetime import datetime
import logging

logging.basicConfig(level=logging.INFO)

def test_custom_scraper():
    print("🚀 Testing Custom FotMob Scraper...")
    
    # 1. Fetch Schedule
    scraper.fetch_season_matches()
    
    # 2. Test Match Lookup (Example: Liverpool vs Bournemouth, Aug 15 2025)
    # Date: 2025-08-15
    dt = datetime(2025, 8, 15)
    match_id = scraper.get_match_id(dt, "Liverpool", "Bournemouth")
    
    print(f"Match ID Found: {match_id}")
    
    if match_id:
        # 3. Fetch Ratings
        ratings = scraper.get_player_ratings(match_id)
        print("Ratings:", ratings)
    else:
        print("❌ Match lookup failed.")

if __name__ == "__main__":
    test_custom_scraper()

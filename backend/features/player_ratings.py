
import logging
import random
from typing import Dict, Tuple, Optional

logger = logging.getLogger(__name__)

class PlayerRatingService:
    """
    Service for fetching player ratings.
    
    Strategies:
    1. Scraper (SofaScore/WhoScored) - For future use/live data.
    2. Simulation - For backfilling historical data based on match stats.
    """
    def __init__(self):
        self.base_rating = 6.8
        from .fotmob_scraper import scraper
        self.scraper = scraper
        self.scraper.fetch_season_matches() # Pre-fetch schedule
        
    def get_ratings_for_match(self, home_team: str, away_team: str, 
                              home_goals: int, away_goals: int,
                              date) -> Dict[str, float]:
        """
        Get ratings for a specific match.
        Strategy: Use FotMob Scraper. Fallback to Simulation if failed.
        """
        # 1. Try Scraper
        try:
            match_id = self.scraper.get_match_id(date, home_team, away_team)
            if match_id:
                ratings = self.scraper.get_player_ratings(match_id)
                if ratings:
                    return ratings
            else:
                pass
                # logger.warning(f"Match not found in FotMob: {home_team} vs {away_team} on {date}")
        except Exception as e:
            logger.error(f"Scraper error: {e}")
            
        # 2. Fallback to Simulation
        # Use simulation for historical data (older than what we scraped) 
        # or if scraping fails, to keep pipeline running.
        return self.simulate_ratings(home_goals, away_goals)
        
    def simulate_ratings(self, home_goals: int, away_goals: int) -> Dict[str, float]:
        """
        Simulate plausible ratings based on the match scoreline.
        
        Logic:
        - Winning team gets higher avg rating.
        - Team scoring goals gets boost.
        - Team conceding gets penalty.
        - Goalkeeper rating correlates inversely with goals conceded.
        - Top player rating correlates with goals scored.
        """
        
        # 1. Average Rating
        # Base + (Goals For * 0.15) - (Goals Conceded * 0.1) + Noise
        h_avg = self.base_rating + (home_goals * 0.15) - (away_goals * 0.1) + random.uniform(-0.1, 0.1)
        a_avg = self.base_rating + (away_goals * 0.15) - (home_goals * 0.1) + random.uniform(-0.1, 0.1)
        
        # Clamp (WhoScored ratings rarely go below 5.5 or above 8.0 avg)
        h_avg = max(5.8, min(7.5, h_avg))
        a_avg = max(5.8, min(7.5, a_avg))
        
        # 2. Top Player Rating (usually MOS)
        # Avg + 1.0 to 2.5 depending on goals
        h_top = h_avg + 1.0 + (home_goals * 0.3) + random.uniform(0, 0.5)
        a_top = a_avg + 1.0 + (away_goals * 0.3) + random.uniform(0, 0.5)
        
        h_top = min(10.0, h_top)
        a_top = min(10.0, a_top)
        
        # 3. Goalkeeper Rating
        # Starts high (6.5), drops with goals. Saves (simulated) boost it back sometimes.
        # If Clean Sheet: Boost
        h_gk = 6.8 - (away_goals * 0.4) + (0.5 if away_goals == 0 else 0) + random.uniform(-0.2, 0.4)
        a_gk = 6.8 - (home_goals * 0.4) + (0.5 if home_goals == 0 else 0) + random.uniform(-0.2, 0.4)
        
        h_gk = max(3.0, min(9.0, h_gk))
        a_gk = max(3.0, min(9.0, a_gk))
        
        return {
            "home_avg_rating": round(h_avg, 2),
            "away_avg_rating": round(a_avg, 2),
            "home_top_player_rating": round(h_top, 2),
            "away_top_player_rating": round(a_top, 2),
            "home_gk_rating": round(h_gk, 2),
            "away_gk_rating": round(a_gk, 2),
            # Simple momentum simulation: Goals * 100 + Random
            "home_momentum_score": round((home_goals * 100.0) + random.uniform(200, 600) + (100 if home_goals > away_goals else 0), 1),
            "away_momentum_score": round((away_goals * 100.0) + random.uniform(200, 600) + (100 if away_goals > home_goals else 0), 1)
        }

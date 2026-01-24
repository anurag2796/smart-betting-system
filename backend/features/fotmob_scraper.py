
import requests
import logging
from datetime import datetime
from typing import Dict, Optional, List
import time
import json

logger = logging.getLogger(__name__)

class FotMobScraper:
    """
    Scraper for FotMob API to fetch player ratings.
    Uses public endpoints. Respects rate limits.
    """
    BASE_URL = "https://www.fotmob.com/api"
    LEAGUE_ID_PL = 47
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })
        self.match_cache = {} # Cache match info by date
        self.team_map = {} # Cache team name to ID
        
    def fetch_season_matches(self, season_str=None):
        """
        Fetch all matches for a season to build a lookup map.
        Endpoint: /leagues?id=47&tab=matches
        Optional season_str (e.g., "2024/2025")
        """
        url = f"{self.BASE_URL}/leagues"
        params = {"id": self.LEAGUE_ID_PL, "tab": "matches"}
        if season_str:
             params['season'] = season_str
             
        try:
            logger.info(f"Fetching FotMob schedule for PL (season={season_str or 'default'})...")
            resp = self.session.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            
            # Structure: data['fixtures']['allMatches'] list
            # Updated based on dump verification
            matches = data.get('fixtures', {}).get('allMatches', [])
            logger.info(f"Fetched {len(matches)} matches from FotMob.")
            
            # Build cache: Date (YYYY-MM-DD) -> List of matches
            for m in matches:
                # Time is like '2023-08-11T19:00:00.000Z'
                # Ensure status exists
                status = m.get('status', {})
                dt_str = status.get('utcTime')
                if not dt_str:
                    continue
                    
                date_key = dt_str.split('T')[0]
                
                if date_key not in self.match_cache:
                    self.match_cache[date_key] = []
                
                # Extract team names (sometimes 'name' or 'shortName')
                h = m.get('home', {})
                a = m.get('away', {})
                
                self.match_cache[date_key].append({
                    'id': m['id'],
                    'home': h.get('name'),
                    'away': a.get('name'),
                    'home_id': h.get('id'),
                    'away_id': a.get('id')
                })
                
            return True
        except Exception as e:
            logger.error(f"Error fetching FotMob season: {e}")
            return False

    def get_match_id(self, date: datetime, home_team: str, away_team: str) -> Optional[int]:
        """
        Find FotMob match ID for a given match.
        """
        date_key = date.strftime("%Y-%m-%d")
        
        # If cache empty for this date, maybe we haven't fetched schedule?
        # For now, assume fetch_season_matches is called.
        # Future improvement: fetch specific season if date is old.
        
        matches = self.match_cache.get(date_key)
        if not matches:
            # logger.warning(f"No FotMob matches found for {date_key}")
            return None
            
        # Fuzzy match teams? Or simpler contains check
        # DB: "Manchester City" -> FotMob: "Man City"?
        # Let's try flexible matching.
        
        for m in matches:
            # Simple normalization
            h_fm = m['home'].lower()
            a_fm = m['away'].lower()
            h_db = home_team.lower()
            a_db = away_team.lower()
            
            # Check if one is substring of other or vice versa
            match_home = (h_fm in h_db) or (h_db in h_fm)
            match_away = (a_fm in a_db) or (a_db in a_fm)
            
            if match_home and match_away:
                return m['id']
                
        return None

    def get_player_ratings(self, match_id: int) -> Dict[str, float]:
        """
        Fetch player ratings for a match.
        Returns: {home_avg, away_avg, home_top, away_top, home_gk, away_gk}
        """
        url = f"{self.BASE_URL}/matchDetails"
        params = {"matchId": match_id}
        
        try:
            resp = self.session.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
            
            # Content -> Lineup
            content = data.get('content', {})
            if not isinstance(content, dict):
                 return None

            lineup = content.get('lineup')
            # Check if lineup is a dict (sometimes it's just False/None if no lineup)
            if not isinstance(lineup, dict):
                return None
            
            home_team = lineup.get('homeTeam', {})
            away_team = lineup.get('awayTeam', {})
            
            if not isinstance(home_team, dict) or not isinstance(away_team, dict):
                return None
            
            if not home_team or not away_team:
                return None
            
            def extract_stats(team_obj):
                # Team Avg
                # Sometimes rating is string or float
                try:
                    avg_rating = float(team_obj.get('rating', 0))
                except:
                    avg_rating = 0.0
                
                # Players
                starters = team_obj.get('starters', [])
                bench = team_obj.get('bench', [])
                all_players = starters + bench
                
                ratings = []
                gk_rating = 0.0
                
                # Assume GK is first starter? Valid heuristic for FotMob
                if starters:
                    gk_p = starters[0]
                    # Check performance
                    perf = gk_p.get('performance', {})
                    try:
                        gk_rating = float(perf.get('rating', 0))
                    except: 
                        gk_rating = 0.0
                        
                for p in all_players:
                    perf = p.get('performance', {})
                    r_val = 0.0
                    try:
                        r_val = float(perf.get('rating', 0))
                    except:
                        pass
                        
                    if r_val > 0:
                        ratings.append(r_val)
                        
                top_rating = max(ratings) if ratings else 0.0
                
                # Recalculate avg if not provided
                if avg_rating == 0 and ratings:
                    avg_rating = sum(ratings) / len(ratings)
                    
                return avg_rating, top_rating, gk_rating

            h_avg, h_top, h_gk = extract_stats(home_team)
            a_avg, a_top, a_gk = extract_stats(away_team)
            
            # Momentum/xT Extraction
            home_momentum = 0.0
            away_momentum = 0.0
            
            momentum = content.get('momentum')
            if isinstance(momentum, dict):
                main = momentum.get('main')
                if isinstance(main, dict):
                    momentum_data = main.get('data', [])
                    if isinstance(momentum_data, list):
                        for item in momentum_data:
                            val = item.get('value', 0)
                            if val > 0:
                                home_momentum += val
                            else:
                                away_momentum += abs(val)
            
            return {
                "home_avg_rating": round(h_avg, 2),
                "away_avg_rating": round(a_avg, 2),
                "home_top_player_rating": round(h_top, 2),
                "away_top_player_rating": round(a_top, 2),
                "home_gk_rating": round(h_gk, 2),
                "away_gk_rating": round(a_gk, 2),
                "home_momentum_score": round(home_momentum, 1),
                "away_momentum_score": round(away_momentum, 1)
            }

        except Exception as e:
            logger.error(f"Error fetching ratings for {match_id}: {e}")
            return None

        except Exception as e:
            logger.error(f"Error fetching ratings for {match_id}: {e}")
            return None

# Singleton to be used
scraper = FotMobScraper()

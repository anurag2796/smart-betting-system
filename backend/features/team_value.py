"""
Team squad value tracker using Transfermarkt data.

Provides market values and squad statistics for football teams to enhance
prediction accuracy. Caches results to minimize API calls.
"""

import requests
from typing import Optional, Dict, Tuple
import logging
from datetime import datetime, timedelta
import json
from pathlib import Path

logger = logging.getLogger(__name__)

# Team name mappings (Transfermarkt uses different names sometimes)
TEAM_NAME_MAPPING = {
    'Man United': 'Manchester United',
    'Man City': 'Manchester City',
    'Spurs': 'Tottenham Hotspur',
    'Newcastle': 'Newcastle United',
    'West Ham': 'West Ham United',
    'Brighton': 'Brighton & Hove Albion',
    'Nott\'m Forest': 'Nottingham Forest',
    'Wolves': 'Wolverhampton Wanderers',
    'Leicester': 'Leicester City',
    # Add more as needed
}

class SquadValueTracker:
    """Fetches and caches team squad market values from Transfermarkt."""
    
    def __init__(self, cache_dir: str = 'data/squad_values'):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache_file = self.cache_dir / 'squad_values_cache.json'
        self.cache = self._load_cache()
        
    def _load_cache(self) -> Dict:
        """Load cached squad values."""
        if self.cache_file.exists():
            try:
                with open(self.cache_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load cache: {e}")
        return {}
    
    def _save_cache(self):
        """Save squad values to cache."""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.cache, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save cache: {e}")
    
    def _normalize_team_name(self, team_name: str) -> str:
        """Convert team name to Transfermarkt format."""
        return TEAM_NAME_MAPPING.get(team_name, team_name)
    
    def get_squad_value(self, team_name: str, force_refresh: bool = False) -> Optional[Tuple[float, float]]:
        """
        Get squad market value and average age for a team.
        
        Args:
            team_name: Name of the team
            force_refresh: Force fetch from API even if cached
            
        Returns:
            Tuple of (market_value_millions, avg_age) or None if not found
        """
        normalized_name = self._normalize_team_name(team_name)
        
        # Check cache (valid for 1 week)
        if not force_refresh and normalized_name in self.cache:
            cached = self.cache[normalized_name]
            cache_time = datetime.fromisoformat(cached['timestamp'])
            if datetime.now() - cache_time < timedelta(days=7):
                return (cached['value'], cached['avg_age'])
        
        # Fetch from Transfermarkt
        try:
            value, age = self._fetch_from_transfermarkt(normalized_name)
            if value is not None:
                # Update cache
                self.cache[normalized_name] = {
                    'value': value,
                    'avg_age': age,
                    'timestamp': datetime.now().isoformat()
                }
                self._save_cache()
                return (value, age)
        except Exception as e:
            logger.error(f"Error fetching squad value for {normalized_name}: {e}")
        
        return None
    
    def _fetch_from_transfermarkt(self, team_name: str) -> Tuple[Optional[float], Optional[float]]:
        """
        Fetch team data from Transfermarkt using search.
        
        Args:
            team_name: Normalized team name
            
        Returns:
            Tuple of (market_value_millions, avg_age)
        """
        logger.info(f"Scraping Transfermarkt for {team_name}...")
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36'
        }
        
        try:
            # 1. Search for team
            search_url = f"https://www.transfermarkt.com/schnellsuche/ergebnis/schnellsuche?query={team_name}"
            response = requests.get(search_url, headers=headers, timeout=10)
            
            if response.status_code != 200:
                logger.warning(f"Search failed for {team_name}: {response.status_code}")
                return self._get_fallback_values(team_name)
            
            # Simple parsing (avoiding heavy BS4 dependency if possible, but regex is brittle)
            # Transfermarkt usually redirects to team page if exact match, or shows list
            # We'll look for the value in the response text if we are on a team page
            
            content = response.text
            
            # Check if we landed on a team page (look for "Total market value")
            if "Total market value" in content:
                # Extract value
                # Format: <a href="..." class="data-header__market-value-wrapper">... €1.20bn ...</a>
                # or €500.00m
                
                # Setup simple extraction
                import re
                
                # Look for market value (e.g., €1.10bn or €500.00m)
                # Patterns: "€([\d\.]+)bn" or "€([\d\.]+)m"
                bn_match = re.search(r'€([\d\.]+)bn', content)
                m_match = re.search(r'€([\d\.]+)m', content)
                
                value = 300.0 # Default
                
                if bn_match:
                    value = float(bn_match.group(1)) * 1000
                elif m_match:
                    value = float(m_match.group(1))
                
                # Look for Average age
                # Pattern: "Average age:</span> <span class=\"content\">25.4</span>"
                age_match = re.search(r'Average age:</span>\s*<span[^>]*>([\d\.]+)</span>', content)
                age = float(age_match.group(1)) if age_match else 26.5
                
                logger.info(f"✅ Found data for {team_name}: €{value}M, {age} years")
                return (value, age)
                
            else:
                logger.warning(f"Could not find team page for {team_name}")
                return self._get_fallback_values(team_name)
                
        except Exception as e:
            logger.error(f"Scraping error for {team_name}: {e}")
            return self._get_fallback_values(team_name)

    def _get_fallback_values(self, team_name: str) -> Tuple[float, float]:
        """Return hardcoded fallback values if scraping fails."""
        TIER_VALUES = {
            # Top 6
            'Manchester City': (1100, 26.5),
            'Arsenal': (1000, 25.8),
            'Liverpool': (950, 26.2),
            'Chelsea': (900, 24.9),
            'Manchester United': (850, 26.1),
            'Tottenham Hotspur': (800, 25.7),
            
            # Mid-table
            'Newcastle United': (650, 25.3),
            'Brighton & Hove Albion': (450, 24.8),
            'Aston Villa': (550, 25.9),
            'West Ham United': (400, 27.1),
            
            # Lower mid-table
            'Fulham': (350, 26.4),
            'Brentford': (380, 25.2),
            'Crystal Palace': (320, 26.8),
            'Wolves': (340, 26.3),
            
            # Lower table
            'Everton': (310, 26.9),
            'Nottingham Forest': (290, 26.1),
            'Bournemouth': (270, 25.4),
            'Luton Town': (120, 27.2),
            'Burnley': (130, 27.5),
            'Sheffield United': (140, 27.8),
        }
        
        if team_name in TIER_VALUES:
            return TIER_VALUES[team_name]
            
        return (300.0, 26.5)
    
    def get_relative_strength(self, home_team: str, away_team: str) -> Dict[str, float]:
        """
        Calculate relative strength metrics between two teams.
        
        Returns:
            Dictionary with value_ratio, value_diff, and age_diff
        """
        home_data = self.get_squad_value(home_team)
        away_data = self.get_squad_value(away_team)
        
        if not home_data or not away_data:
            return {
                'value_ratio': 1.0,
                'value_diff': 0.0,
                'age_diff': 0.0
            }
        
        home_value, home_age = home_data
        away_value, away_age = away_data
        
        return {
            'value_ratio': home_value / away_value if away_value > 0 else 1.0,
            'value_diff': home_value - away_value,
            'age_diff': home_age - away_age
        }


# Singleton instance
_tracker = None

def get_tracker() -> SquadValueTracker:
    """Get or create the global squad value tracker instance."""
    global _tracker
    if _tracker is None:
        _tracker = SquadValueTracker()
    return _tracker


if __name__ == "__main__":
    # Test the tracker
    tracker = get_tracker()
    
    print("Testing Squad Value Tracker")
    print("=" * 50)
    
    # Test a few teams
    test_teams = [
        ('Manchester City', 'Arsenal'),
        ('Liverpool', 'Everton'),
        ('Brighton', 'Brentford')
    ]
    
    for home, away in test_teams:
        home_data = tracker.get_squad_value(home)
        away_data = tracker.get_squad_value(away)
        metrics = tracker.get_relative_strength(home, away)
        
        print(f"\n{home} vs {away}")
        if home_data:
            print(f"  {home}: €{home_data[0]:.1f}M, Age {home_data[1]:.1f}")
        if away_data:
            print(f"  {away}: €{away_data[0]:.1f}M, Age {away_data[1]:.1f}")
        print(f"  Value ratio: {metrics['value_ratio']:.2f}")
        print(f"  Value diff: €{metrics['value_diff']:.1f}M")

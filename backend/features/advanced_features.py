"""
Advanced features from existing match data - NO EXTERNAL APIS NEEDED.

Extracts richer features from historical match results we already have:
- Head-to-head history
- Home/away form splits
- Rest days between matches
- Win/loss streaks
- Goal difference trends
- Opponent strength metrics
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

logger = logging.getLogger(__name__)


class FreeFeatureEngineer:
    """Extract advanced features from existing data without external APIs."""
    
    def __init__(self, matches_df: pd.DataFrame):
        """
        Initialize with historical matches.
        
        Args:
            matches_df: DataFrame with columns: date, home_team_id, away_team_id,
                       full_time_result, home_score, away_score
        """
        self.matches = matches_df.sort_values('date')
        
    def get_head_to_head_stats(self, home_team_id: int, away_team_id: int, 
                               current_date: datetime, lookback_years: int = 5) -> Dict:
        """Get historical head-to-head stats between two teams."""
        cutoff = current_date - timedelta(days=365 * lookback_years)
        
        h2h = self.matches[
            (self.matches['date'] < current_date) &
            (self.matches['date'] >= cutoff) &
            (
                ((self.matches['home_team_id'] == home_team_id) & 
                 (self.matches['away_team_id'] == away_team_id)) |
                ((self.matches['home_team_id'] == away_team_id) & 
                 (self.matches['away_team_id'] == home_team_id))
            )
        ]
        
        if len(h2h) == 0:
            return {
                'h2h_matches': 0,
                'h2h_home_wins': 0,
                'h2h_draws': 0,
                'h2h_away_wins': 0,
                'h2h_avg_goals': 0
            }
        
        # Count results from home team's perspective
        home_wins = len(h2h[
            ((h2h['home_team_id'] == home_team_id) & (h2h['full_time_result'] == 'H')) |
            ((h2h['away_team_id'] == home_team_id) & (h2h['full_time_result'] == 'A'))
        ])
        
        draws = len(h2h[h2h['full_time_result'] == 'D'])
        away_wins = len(h2h) - home_wins - draws
        
        avg_goals = (h2h['home_score'] + h2h['away_score']).mean()
        
        return {
            'h2h_matches': len(h2h),
            'h2h_home_wins': home_wins,
            'h2h_draws': draws,
            'h2h_away_wins': away_wins,
            'h2h_avg_goals': avg_goals
        }
    
    def get_form_split(self, team_id: int, current_date: datetime,
                       last_n: int = 5, home_only: bool = False, 
                       away_only: bool = False) -> Dict:
        """Get team's recent form, optionally split by venue."""
        recent = self.matches[
            (self.matches['date'] < current_date) &
            (
                (self.matches['home_team_id'] == team_id) |
                (self.matches['away_team_id'] == team_id)
            )
        ].tail(last_n * 2)  # Get extra to filter by venue
        
        if home_only:
            recent = recent[recent['home_team_id'] == team_id]
        elif away_only:
            recent = recent[recent['away_team_id'] == team_id]
        
        recent = recent.tail(last_n)
        
        if len(recent) == 0:
            return {'form_points': 0, 'form_gf': 0, 'form_ga': 0, 'form_matches': 0}
        
        points = 0
        goals_for = 0
        goals_against = 0
        
        for _, match in recent.iterrows():
            is_home = match['home_team_id'] == team_id
            result = match['full_time_result']
            
            if is_home:
                goals_for += match['home_score']
                goals_against += match['away_score']
                if result == 'H':
                    points += 3
                elif result == 'D':
                    points += 1
            else:
                goals_for += match['away_score']
                goals_against += match['home_score']
                if result == 'A':
                    points += 3
                elif result == 'D':
                    points += 1
        
        return {
            'form_points': points,
            'form_gf': goals_for,
            'form_ga': goals_against,
            'form_matches': len(recent)
        }
    
    def get_rest_days(self, team_id: int, current_date: datetime) -> int:
        """Get days since team's last match."""
        recent = self.matches[
            (self.matches['date'] < current_date) &
            (
                (self.matches['home_team_id'] == team_id) |
                (self.matches['away_team_id'] == team_id)
            )
        ].tail(1)
        
        if len(recent) == 0:
            return 7  # Default to 1 week
        
        last_match = recent.iloc[0]['date']
        return (current_date - last_match).days
    
    def get_streak(self, team_id: int, current_date: datetime, 
                   max_matches: int = 10) -> Dict:
        """Get current win/draw/loss streak."""
        recent = self.matches[
            (self.matches['date'] < current_date) &
            (
                (self.matches['home_team_id'] == team_id) |
                (self.matches['away_team_id'] == team_id)
            )
        ].tail(max_matches)
        
        if len(recent) == 0:
            return {'streak_type': 'none', 'streak_length': 0}
        
        # Get most recent result type
        last_match = recent.iloc[-1]
        is_home = last_match['home_team_id'] == team_id
        result = last_match['full_time_result']
        
        if (is_home and result == 'H') or (not is_home and result == 'A'):
            streak_type = 'win'
        elif result == 'D':
            streak_type = 'draw'
        else:
            streak_type = 'loss'
        
        # Count consecutive matches with same result
        streak_length = 1
        for i in range(len(recent) - 2, -1, -1):
            match = recent.iloc[i]
            is_home = match['home_team_id'] == team_id
            result = match['full_time_result']
            
            match_outcome = 'none'
            if (is_home and result == 'H') or (not is_home and result == 'A'):
                match_outcome = 'win'
            elif result == 'D':
                match_outcome = 'draw'
            else:
                match_outcome = 'loss'
            
            if match_outcome == streak_type:
                streak_length += 1
            else:
                break
        
        return {'streak_type': streak_type, 'streak_length': streak_length}
    
    def get_all_features(self, home_team_id: int, away_team_id: int,
                        match_date: datetime) -> Dict:
        """Get all free features for a match."""
        # Head to head
        h2h = self.get_head_to_head_stats(home_team_id, away_team_id, match_date)
        
        # Overall form (last 5)
        home_form = self.get_form_split(home_team_id, match_date, last_n=5)
        away_form = self.get_form_split(away_team_id, match_date, last_n=5)
        
        # Venue-specific form
        home_home_form = self.get_form_split(home_team_id, match_date, last_n=3, home_only=True)
        away_away_form = self.get_form_split(away_team_id, match_date, last_n=3, away_only=True)
        
        # Rest days
        home_rest = self.get_rest_days(home_team_id, match_date)
        away_rest = self.get_rest_days(away_team_id, match_date)
        
        # Streaks
        home_streak = self.get_streak(home_team_id, match_date)
        away_streak = self.get_streak(away_team_id, match_date)
        
        return {
            # H2H
            **h2h,
            
            # Overall form
            'home_form_points': home_form['form_points'],
            'home_form_gf': home_form['form_gf'],
            'home_form_ga': home_form['form_ga'],
            'away_form_points': away_form['form_points'],
            'away_form_gf': away_form['form_gf'],
            'away_form_ga': away_form['form_ga'],
            
            # Venue form
            'home_home_points': home_home_form['form_points'],
            'away_away_points': away_away_form['form_points'],
            
            # Rest
            'home_rest_days': home_rest,
            'away_rest_days': away_rest,
            'rest_advantage': home_rest - away_rest,
            
            # Streaks
            'home_win_streak': home_streak['streak_length'] if home_streak['streak_type'] == 'win' else 0,
            'home_loss_streak': home_streak['streak_length'] if home_streak['streak_type'] == 'loss' else 0,
            'away_win_streak': away_streak['streak_length'] if away_streak['streak_type'] == 'win' else 0,
            'away_loss_streak': away_streak['streak_length'] if away_streak['streak_type'] == 'loss' else 0,
        }


# Example usage
if __name__ == "__main__":
    # This would load from database in practice
    import asyncio
    from backend.database import AsyncSessionLocal, Match
    from sqlalchemy import select
    
    async def test():
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(Match).where(Match.full_time_result.isnot(None)).limit(1000)
            )
            matches = result.scalars().all()
            
            # Convert to DataFrame
            data = []
            for m in matches:
                data.append({
                    'date': m.date,
                    'home_team_id': m.home_team_id,
                    'away_team_id': m.away_team_id,
                    'full_time_result': m.full_time_result,
                    'home_score': m.home_score or 0,
                    'away_score': m.away_score or 0
                })
            
            df = pd.DataFrame(data)
            engineer = FreeFeatureEngineer(df)
            
            # Test on a sample match
            if len(matches) > 10:
                test_match = matches[-1]
                features = engineer.get_all_features(
                    test_match.home_team_id,
                    test_match.away_team_id,
                    test_match.date
                )
                
                print("Sample Features (FREE):")
                for key, value in features.items():
                    print(f"  {key}: {value}")
    
    asyncio.run(test())

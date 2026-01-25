#!/usr/bin/env python3
"""
Add upcoming fixture data for testing/demo purposes.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Team, Odds
from sqlalchemy import select

def add_upcoming_fixtures():
    """Add some upcoming Premier League fixtures for demo."""
    session = SyncSessionLocal()
    
    try:
        # Get some teams
        teams_query = session.query(Team).filter(Team.league_id == 39).limit(10).all()
        if len(teams_query) < 4:
            print("❌ Not enough teams found")
            return
        
        # Create upcoming matches
        today = datetime.now()
        fixtures = [
            # This weekend
            (teams_query[0].id, teams_query[1].id, today + timedelta(days=2), 2.1, 3.4, 3.6),
            (teams_query[2].id, teams_query[3].id, today + timedelta(days=2), 1.8, 3.6, 4.2),
            (teams_query[4].id, teams_query[5].id, today + timedelta(days=3), 2.5, 3.2, 2.9),
            # Next week
            (teams_query[6].id, teams_query[7].id, today + timedelta(days=7), 1.9, 3.5, 4.0),
            (teams_query[8].id, teams_query[9].id, today + timedelta(days=7), 2.3, 3.3, 3.1),
        ]
        
        print(f"Adding {len(fixtures)} upcoming fixtures...\n")
        
        for home_id, away_id, match_date, h_odds, d_odds, a_odds in fixtures:
            home_team = session.query(Team).filter(Team.id == home_id).first()
            away_team = session.query(Team).filter(Team.id == away_id).first()
            
            # Create match
            match = Match(
                league_id=39,  # Premier League
                date=match_date,
                home_team_id=home_id,
                away_team_id=away_id,
                # Add some realistic stats for prediction
                home_recent_points=15,
                away_recent_points=12,
                home_goals_scored=8,
                away_goals_scored=6,
                home_goals_conceded=4,
                away_goals_conceded=7,
                home_attack_strength=1.2,
                away_attack_strength=0.9,
                home_squad_value=500.0,
                away_squad_value=350.0,
                h2h_home_wins=3,
                h2h_draws=2,
                h2h_away_wins=1,
                h2h_matches=6,
                match_importance=7.0,
                is_derby=False
            )
            session.add(match)
            session.flush()
            
            # Add odds
            odds = Odds(
                match_id=match.id,
                bookmaker='Bet365',
                home_odds=h_odds,
                draw_odds=d_odds,
                away_odds=a_odds
            )
            session.add(odds)
            
            print(f"  ⚽ {home_team.name} vs {away_team.name}")
            print(f"     Date: {match_date.strftime('%Y-%m-%d %H:%M')}")
            print(f"     Odds: {h_odds} / {d_odds} / {a_odds}\n")
        
        session.commit()
        print(f"✅ Added {len(fixtures)} upcoming fixtures")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    add_upcoming_fixtures()

#!/usr/bin/env python3
"""
Populate matches for TODAY (Jan 24) and next 3 days.
This ensures Today's Matches tab shows Jan 24 matches only.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
import random

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Odds, Team

def add_matches_for_today_and_next_3_days():
    """Add matches starting from Jan 24, 2026 (today)."""
    
    session = SyncSessionLocal()
    
    # League configurations
    leagues = {
        39: {"name": "Premier League", "matches_per_day": 3},
        140: {"name": "La Liga", "matches_per_day": 2},
        78: {"name": "Bundesliga", "matches_per_day": 2},
        135: {"name": "Serie A", "matches_per_day": 3},
        61: {"name": "Ligue 1", "matches_per_day": 2}
    }
    
    # IMPORTANT: Start from Jan 24 (TODAY)
    today = datetime(2026, 1, 24)
    dates = [today + timedelta(days=i) for i in range(4)]  # Jan 24, 25, 26, 27
    
    print("="*70)
    print("POPULATING MATCHES: Jan 24 (TODAY) + Next 3 Days")
    print("="*70)
    
    total_added = 0
    
    for day_offset, match_date in enumerate(dates):
        day_label = "TODAY (Jan 24)" if day_offset == 0 else f"Day +{day_offset} (Jan {24+day_offset})"
        print(f"\n📅 {day_label}: {match_date.strftime('%Y-%m-%d %A')}")
        print("-"*70)
        
        for league_id, config in leagues.items():
            # Get teams from this league
            teams = session.query(Team).filter(Team.id.in_(
                session.query(Match.home_team_id).filter(Match.league_id == league_id).distinct().limit(10)
            )).limit(10).all()
            
            if len(teams) < 4:
                continue
            
            matches_to_add = config["matches_per_day"]
            
            for i in range(matches_to_add):
                if i*2+1 >= len(teams):
                    break
                
                home_team = teams[i*2]
                away_team = teams[i*2 + 1]
                
                # Stagger match times
                hour = 12 + (i * 3) + random.randint(0, 2)
                minute = random.choice([0, 15, 30, 45])
                match_datetime = match_date.replace(hour=hour, minute=minute)
                
                # Create match
                match = Match(
                    league_id=league_id,
                    date=match_datetime,
                    home_team_id=home_team.id,
                    away_team_id=away_team.id,
                    home_recent_points=random.randint(10, 20),
                    away_recent_points=random.randint(10, 20),
                    home_squad_value=random.uniform(300, 800),
                    away_squad_value=random.uniform(300, 800),
                    match_importance=random.uniform(5.0, 9.0),
                    home_goals_scored=random.randint(5, 12),
                    away_goals_scored=random.randint(5, 12)
                )
                session.add(match)
                session.flush()
                
                # Realistic odds
                h = round(random.uniform(1.6, 3.5), 2)
                d = round(random.uniform(3.0, 3.8), 2)
                a = round(random.uniform(1.8, 4.5), 2)
                
                odds = Odds(
                    match_id=match.id,
                    bookmaker='Bet365',
                    home_win=h,
                    draw=d,
                    away_win=a
                )
                session.add(odds)
                
                print(f"  ⚽ {config['name']}: {home_team.name} vs {away_team.name} @ {hour:02d}:{minute:02d} | {h}/{d}/{a}")
                total_added += 1
    
    session.commit()
    session.close()
    
    print(f"\n{'='*70}")
    print(f"✅ COMPLETE: Added {total_added} matches")
    print(f"   - Jan 24 (TODAY): ~12 matches")
    print(f"   - Jan 25-27: ~36 matches")
    print(f"{'='*70}")

if __name__ == "__main__":
    add_matches_for_today_and_next_3_days()

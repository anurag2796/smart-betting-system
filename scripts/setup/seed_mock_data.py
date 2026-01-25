
import sys
import os
from pathlib import Path
import random
from datetime import datetime, timedelta

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Team, init_db, sync_engine, Base

def seed_data():
    # Ensure tables exist
    Base.metadata.create_all(bind=sync_engine)
    
    session = SyncSessionLocal()
    
    # Check if data exists
    if session.query(Match).count() > 0:
        print("Data already exists. Skipping seed.")
        session.close()
        return

    print("Seeding mock data...")
    
    # Create Teams
    teams = ["Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton", 
             "Burnley", "Chelsea", "Crystal Palace", "Everton", "Fulham", 
             "Liverpool", "Luton", "Man City", "Man Utd", "Newcastle", 
             "Nott'm Forest", "Sheffield Utd", "Tottenham", "West Ham", "Wolves"]
    
    team_objs = []
    for t_name in teams:
        existing = session.query(Team).filter(Team.name == t_name).first()
        if existing:
            team_objs.append(existing)
        else:
            t = Team(name=t_name)
            session.add(t)
            team_objs.append(t)
    
    session.commit()
    
    # Reload teams to get IDs
    team_objs = session.query(Team).all()
    
    # Create Matches
    matches = []
    start_date = datetime(2023, 8, 11)
    
    for i in range(200):
        home = random.choice(team_objs)
        away = random.choice([t for t in team_objs if t.id != home.id])
        
        m = Match(
            league_id=39,
            date=start_date + timedelta(days=i),
            home_team_id=home.id,
            away_team_id=away.id,
            home_score=random.randint(0, 5),
            away_score=random.randint(0, 5),
            full_time_result=random.choice(['H', 'D', 'A']),
            
            # Random Stats
            home_xg=random.uniform(0.5, 3.5),
            away_xg=random.uniform(0.5, 3.5),
            
            home_goals_scored=random.uniform(1.0, 3.0),
            away_goals_scored=random.uniform(1.0, 3.0),
            home_goals_conceded=random.uniform(0.5, 2.0),
            away_goals_conceded=random.uniform(0.5, 2.0),
            
            # Clustering features
            home_attack_strength=random.uniform(0.8, 1.5),
            away_attack_strength=random.uniform(0.8, 1.5),
            home_squad_value=random.uniform(100, 1000),
            away_squad_value=random.uniform(100, 1000),
            home_squad_avg_age=random.uniform(24, 29),
            away_squad_avg_age=random.uniform(24, 29),
            
            home_momentum_score=random.uniform(300, 600),
            away_momentum_score=random.uniform(300, 600)
        )
        session.add(m)
    
    session.commit()
    print("Seeding complete: 100 matches created.")
    session.close()

if __name__ == "__main__":
    seed_data()

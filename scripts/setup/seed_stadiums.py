#!/usr/bin/env python3
"""
Seed Stadium Data
Populates the stadiums table with location data for major football teams.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Stadium, Team, sync_engine, Base

# Stadium data for Premier League teams (2023/24 season)
PREMIER_LEAGUE_STADIUMS = [
    {"team": "Arsenal", "stadium": "Emirates Stadium", "city": "London", "lat": 51.5549, "lon": -0.1084, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Aston Villa", "stadium": "Villa Park", "city": "Birmingham", "lat": 52.5094, "lon": -1.8847, "avg_temp": 10.5, "tz": "Europe/London"},
    {"team": "Bournemouth", "stadium": "Vitality Stadium", "city": "Bournemouth", "lat": 50.7351, "lon": -1.8381, "avg_temp": 11.5, "tz": "Europe/London"},
    {"team": "Brentford", "stadium": "Gtech Community Stadium", "city": "London", "lat": 51.4907, "lon": -0.2889, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Brighton", "stadium": "American Express Stadium", "city": "Brighton", "lat": 50.8609, "lon": -0.0832, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Burnley", "stadium": "Turf Moor", "city": "Burnley", "lat": 53.7889, "lon": -2.2303, "avg_temp": 9.5, "tz": "Europe/London"},
    {"team": "Chelsea", "stadium": "Stamford Bridge", "city": "London", "lat": 51.4816, "lon": -0.1909, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Crystal Palace", "stadium": "Selhurst Park", "city": "London", "lat": 51.3984, "lon": -0.0854, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Everton", "stadium": "Goodison Park", "city": "Liverpool", "lat": 53.4388, "lon": -2.9663, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Fulham", "stadium": "Craven Cottage", "city": "London", "lat": 51.4748, "lon": -0.2217, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Liverpool", "stadium": "Anfield", "city": "Liverpool", "lat": 53.4308, "lon": -2.9609, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Luton", "stadium": "Kenilworth Road", "city": "Luton", "lat": 51.8841, "lon": -0.4317, "avg_temp": 10.5, "tz": "Europe/London"},
    {"team": "Man City", "stadium": "Etihad Stadium", "city": "Manchester", "lat": 53.4831, "lon": -2.2004, "avg_temp": 9.7, "tz": "Europe/London"},
    {"team": "Man Utd", "stadium": "Old Trafford", "city": "Manchester", "lat": 53.4631, "lon": -2.2913, "avg_temp": 9.7, "tz": "Europe/London"},
    {"team": "Newcastle", "stadium": "St James' Park", "city": "Newcastle", "lat": 54.9756, "lon": -1.6217, "avg_temp": 9.0, "tz": "Europe/London"},
    {"team": "Nott'm Forest", "stadium": "City Ground", "city": "Nottingham", "lat": 52.9397, "lon": -1.1325, "avg_temp": 10.0, "tz": "Europe/London"},
    {"team": "Sheffield Utd", "stadium": "Bramall Lane", "city": "Sheffield", "lat": 53.3703, "lon": -1.4708, "avg_temp": 9.5, "tz": "Europe/London"},
    {"team": "Tottenham", "stadium": "Tottenham Hotspur Stadium", "city": "London", "lat": 51.6042, "lon": -0.0665, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "West Ham", "stadium": "London Stadium", "city": "London", "lat": 51.5386, "lon": -0.0165, "avg_temp": 11.0, "tz": "Europe/London"},
    {"team": "Wolves", "stadium": "Molineux Stadium", "city": "Wolverhampton", "lat": 52.5902, "lon": -2.1304, "avg_temp": 9.8, "tz": "Europe/London"},
]

def seed_stadiums():
    """Seed stadium data into database."""
    # Create tables if they don't exist
    Base.metadata.create_all(bind=sync_engine)
    
    session = SyncSessionLocal()
    
    try:
        print("Seeding stadium data...")
        added = 0
        updated = 0
        
        for stadium_data in PREMIER_LEAGUE_STADIUMS:
            # Find team
            team = session.query(Team).filter(Team.name == stadium_data["team"]).first()
            
            if not team:
                print(f"  ⚠️  Team '{stadium_data['team']}' not found. Skipping.")
                continue
            
            # Check if stadium exists
            existing = session.query(Stadium).filter(Stadium.team_id == team.id).first()
            
            if existing:
                # Update
                existing.name = stadium_data["stadium"]
                existing.city = stadium_data["city"]
                existing.latitude = stadium_data["lat"]
                existing.longitude = stadium_data["lon"]
                existing.avg_temperature = stadium_data["avg_temp"]
                existing.timezone = stadium_data["tz"]
                updated += 1
                print(f"  ✓ Updated: {stadium_data['team']} - {stadium_data['stadium']}")
            else:
                # Create
                stadium = Stadium(
                    team_id=team.id,
                    name=stadium_data["stadium"],
                    city=stadium_data["city"],
                    latitude=stadium_data["lat"],
                    longitude=stadium_data["lon"],
                    avg_temperature=stadium_data["avg_temp"],
                    timezone=stadium_data["tz"]
                )
                session.add(stadium)
                added += 1
                print(f"  ✓ Added: {stadium_data['team']} - {stadium_data['stadium']}")
        
        session.commit()
        print(f"\n✅ Seeding complete: {added} added, {updated} updated")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error seeding stadiums: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    seed_stadiums()

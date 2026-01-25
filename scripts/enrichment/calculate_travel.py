#!/usr/bin/env python3
"""
Calculate Travel & Climate Features
Calculates travel distance, timezone difference, and climate shock for each match.
"""

import sys
import os
from pathlib import Path
import math

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Stadium, Team
from sqlalchemy.orm import joinedload

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Calculate distance between two points on Earth using Haversine formula.
    Returns distance in kilometers.
    """
    R = 6371  # Earth's radius in kilometers
    
    # Convert to radians
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    
    # Haversine formula
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c

def calculate_travel_features():
    """Calculate travel distance and climate shock for all matches."""
    session = SyncSessionLocal()
    
    try:
        # Load all matches with team relationships
        matches = session.query(Match).options(
            joinedload(Match.home_team),
            joinedload(Match.away_team)
        ).all()
        
        print(f"Processing {len(matches)} matches...")
        updated = 0
        skipped = 0
        
        for match in matches:
            # Get stadiums
            home_stadium = session.query(Stadium).filter(
                Stadium.team_id == match.home_team_id
            ).first()
            
            away_stadium = session.query(Stadium).filter(
                Stadium.team_id == match.away_team_id
            ).first()
            
            if not home_stadium or not away_stadium:
                skipped += 1
                continue
            
            # Calculate travel distance
            distance = haversine_distance(
                away_stadium.latitude, away_stadium.longitude,
                home_stadium.latitude, home_stadium.longitude
            )
            match.travel_distance = round(distance, 2)
            
            # Calculate climate shock (away team's home climate vs match location)
            if home_stadium.avg_temperature and away_stadium.avg_temperature:
                match.climate_shock = round(
                    abs(home_stadium.avg_temperature - away_stadium.avg_temperature), 2
                )
            
            # Timezone difference (simplified - all UK teams same timezone for now)
            # Could be enhanced for European competitions
            match.timezone_diff = 0
            
            updated += 1
            
            if updated % 50 == 0:
                print(f"  Processed {updated} matches...")
        
        session.commit()
        print(f"\n✅ Travel features calculated:")
        print(f"   Updated: {updated} matches")
        print(f"   Skipped: {skipped} matches (missing stadium data)")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error calculating travel features: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    calculate_travel_features()

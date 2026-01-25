#!/usr/bin/env python3
"""
Add Weather Data (Mock Version)
Adds realistic mock weather data to matches.
In production, replace with real weather API calls (OpenWeatherMap, etc.)
"""

import sys
import os
from pathlib import Path
import random
from datetime import datetime

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match

def get_mock_weather(match_date, latitude):
    """
    Generate realistic mock weather based on date and location.
    In production, replace with actual weather API call.
    """
    month = match_date.month
    
    # Seasonal temperatures for UK (rough approximation)
    if month in [12, 1, 2]:  # Winter
        temp = random.uniform(2, 8)
        precip = random.uniform(0, 15)
        wind = random.uniform(15, 35)
    elif month in [3, 4, 5]:  # Spring
        temp = random.uniform(8, 15)
        precip = random.uniform(0, 10)
        wind = random.uniform(10, 25)
    elif month in [6, 7, 8]:  # Summer
        temp = random.uniform(15, 25)
        precip = random.uniform(0, 5)
        wind = random.uniform(5, 20)
    else:  # Autumn
        temp = random.uniform(10, 16)
        precip = random.uniform(0, 12)
        wind = random.uniform(10, 28)
    
    # Adjust for latitude (North = colder)
    temp_adjustment = (latitude - 51.5) * -0.5  # Cooler in the north
    temp += temp_adjustment
    
    return {
        'temperature': round(temp, 1),
        'precipitation': round(precip, 1),
        'wind_speed': round(wind, 1)
    }

def add_weather_data():
    """Add mock weather data to all matches."""
    session = SyncSessionLocal()
    
    try:
        matches = session.query(Match).all()
        
        print(f"Adding weather data to {len(matches)} matches...")
        updated = 0
        
        for match in matches:
            # Mock: assume match at home stadium (latitude ~51.5 for London)
            # In production, get actual stadium latitude
            latitude = 51.5 + random.uniform(-3, 3)  # Vary across UK
            
            weather = get_mock_weather(match.date, latitude)
            
            match.match_temperature = weather['temperature']
            match.match_precipitation = weather['precipitation']
            match.match_wind_speed = weather['wind_speed']
            
            updated += 1
            
            if updated % 50 == 0:
                print(f"  Processed {updated} matches...")
        
        session.commit()
        print(f"\n✅ Weather data added to {updated} matches")
        print("⚠️  Note: This is MOCK data. In production, use a real weather API.")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error adding weather data: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    add_weather_data()

#!/usr/bin/env python3
"""
Real Weather Data Enrichment Script
Uses Visual Crossing Weather API to add historical weather data to matches.

Features:
- Rate limiting (configurable daily limit)
- Resume capability (skip already enriched)
- Retry logic with exponential backoff
- Progress tracking and logging
- Batch processing
"""

import sys
import os
from pathlib import Path
import requests
from datetime import datetime
import time
import json
from dotenv import load_dotenv

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Stadium
from sqlalchemy import and_

# Load environment variables
load_dotenv()

# Configuration
API_KEY = os.getenv('VISUAL_CROSSING_API_KEY')
BASE_URL = "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline"
DAILY_LIMIT = int(os.getenv('WEATHER_API_DAILY_LIMIT', 1000))
PROGRESS_FILE = "logs/weather_enrichment_progress.json"

def load_progress():
    """Load enrichment progress from file."""
    if os.path.exists(PROGRESS_FILE):
        with open(PROGRESS_FILE, 'r') as f:
            return json.load(f)
    return {'processed_match_ids': [], 'total_processed': 0, 'api_calls_today': 0, 'last_run_date': None}

def save_progress(progress):
    """Save enrichment progress to file."""
    os.makedirs(os.path.dirname(PROGRESS_FILE), exist_ok=True)
    with open(PROGRESS_FILE, 'w') as f:
        json.dump(progress, f, indent=2)

def get_weather_for_match(latitude, longitude, date, retry_count=0):
    """
    Query Visual Crossing API for historical weather.
    
    Args:
        latitude: Stadium latitude
        longitude: Stadium longitude
        date: Match date (datetime object)
        retry_count: Current retry attempt
    
    Returns:
        dict: {temperature, precipitation, wind_speed} or None on failure
    """
    if not API_KEY:
        raise ValueError("VISUAL_CROSSING_API_KEY not set in .env file")
    
    date_str = date.strftime('%Y-%m-%d')
    url = f"{BASE_URL}/{latitude},{longitude}/{date_str}"
    
    params = {
        'key': API_KEY,
        'unitGroup': 'metric',
        'include': 'days',
        'elements': 'temp,precip,windspeed'
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            day = data['days'][0]
            return {
                'temperature': day.get('temp'),
                'precipitation': day.get('precip', 0),
                'wind_speed': day.get('windspeed')
            }
        elif response.status_code == 429:  # Rate limit
            print(f"⚠️  Rate limit reached. Wait and retry...")
            if retry_count < 3:
                time.sleep(60)  # Wait 1 minute
                return get_weather_for_match(latitude, longitude, date, retry_count + 1)
            return None
        else:
            print(f"❌ API Error {response.status_code}: {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        if retry_count < 3:
            time.sleep(5 * (retry_count + 1))  # Exponential backoff
            return get_weather_for_match(latitude, longitude, date, retry_count + 1)
        return None

def enrich_weather_data(limit=None, force=False):
    """
    Enrich matches with real weather data.
    
    Args:
        limit: Maximum number of matches to process (None = all)
        force: Re-process already enriched matches
    """
    print("="*70)
    print("🌦️  REAL WEATHER DATA ENRICHMENT")
    print("="*70)
    
    # Load progress
    progress = load_progress()
    
    # Reset daily counter if new day
    today = datetime.now().strftime('%Y-%m-%d')
    if progress['last_run_date'] != today:
        progress['api_calls_today'] = 0
        progress['last_run_date'] = today
        save_progress(progress)
    
    # Check if we've hit daily limit
    remaining_today = DAILY_LIMIT - progress['api_calls_today']
    if remaining_today <= 0 and not force:
        print(f"⚠️  Daily API limit reached ({DAILY_LIMIT} calls)")
        print(f"   Wait until tomorrow or increase limit in .env")
        return
    
    print(f"📊 Daily API budget: {remaining_today}/{DAILY_LIMIT} calls remaining")
    
    if limit:
        limit = min(limit, remaining_today)
    else:
        limit = remaining_today
    
    session = SyncSessionLocal()
    
    try:
        # Query matches that need weather data
        if force:
            query = session.query(Match)
        else:
            query = session.query(Match).filter(
                Match.match_temperature.is_(None)
            )
        
        # Skip already processed matches
        if not force:
            query = query.filter(
                ~Match.id.in_(progress['processed_match_ids'])
            )
        
        matches = query.order_by(Match.date.desc()).limit(limit).all()
        
        total = len(matches)
        print(f"\n🎯 Processing {total} matches...")
        
        if total == 0:
            print("✅ All matches already enriched!")
            return
        
        enriched = 0
        failed = 0
        skipped = 0
        
        for i, match in enumerate(matches, 1):
            # Get home stadium for weather location
            home_stadium = session.query(Stadium).filter(
                Stadium.team_id == match.home_team_id
            ).first()
            
            if not home_stadium or not home_stadium.latitude:
                print(f"⚠️  [{i}/{total}] Match {match.id}: No stadium data, skipping")
                skipped += 1
                continue
            
            # Fetch weather
            weather = get_weather_for_match(
                home_stadium.latitude,
                home_stadium.longitude,
                match.date
            )
            
            if weather:
                match.match_temperature = weather['temperature']
                match.match_precipitation = weather['precipitation']
                match.match_wind_speed = weather['wind_speed']
                
                enriched += 1
                progress['api_calls_today'] += 1
                progress['processed_match_ids'].append(match.id)
                progress['total_processed'] += 1
                
                print(f"✅ [{i}/{total}] Match {match.id}: {weather['temperature']}°C, {weather['precipitation']}mm rain")
            else:
                failed += 1
                print(f"❌ [{i}/{total}] Match {match.id}: Failed to fetch weather")
            
            # Commit periodically
            if i % 50 == 0:
                session.commit()
                save_progress(progress)
                print(f"   💾 Progress saved ({i}/{total})")
            
            # Small delay to be respectful to API
            time.sleep(0.5)
        
        # Final commit
        session.commit()
        save_progress(progress)
        
        print("\n" + "="*70)
        print("📈 ENRICHMENT COMPLETE")
        print("="*70)
        print(f"✅ Enriched: {enriched} matches")
        print(f"⚠️  Skipped:  {skipped} matches (missing stadium)")
        print(f"❌ Failed:   {failed} matches")
        print(f"📊 API Calls Used Today: {progress['api_calls_today']}/{DAILY_LIMIT}")
        print(f"🎯 Total Processed (All Time): {progress['total_processed']}")
        
    except Exception as e:
        session.rollback()
        print(f"\n❌ ERROR: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Enrich matches with real weather data')
    parser.add_argument('--limit', type=int, help='Max matches to process (default: daily limit)')
    parser.add_argument('--force', action='store_true', help='Re-process already enriched matches')
    
    args = parser.parse_args()
    
    enrich_weather_data(limit=args.limit, force=args.force)

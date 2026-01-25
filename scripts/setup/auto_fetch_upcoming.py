#!/usr/bin/env python3
"""
Automatic match and odds fetcher from API-Football.
Fetches upcoming fixtures and betting odds automatically.
"""

import os
import sys
from pathlib import Path
from datetime import datetime, timedelta
import requests
from time import sleep

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Odds, Team
from sqlalchemy import select

# API-Football configuration
API_KEY = os.getenv('API_FOOTBALL_KEY', '2a389854b292ad7f1f4d22a03b356f32')
BASE_URL = 'https://v3.football.api-sports.io'

LEAGUE_IDS = {
    39: 'Premier League',
    140: 'La Liga',  
    78: 'Bundesliga',
    135: 'Serie A',
    61: 'Ligue 1'
}

def fetch_upcoming_fixtures(league_id, season=2024):
    """Fetch upcoming fixtures for a league from API-Football."""
    
    headers = {
        'x-rapidapi-host': 'v3.football.api-sports.io',
        'x-rapidapi-key': API_KEY
    }
    
    # Get fixtures from next 7 days
    date_from = datetime.now().strftime('%Y-%m-%d')
    date_to = (datetime.now() + timedelta(days=7)).strftime('%Y-%m-%d')
    
    url = f"{BASE_URL}/fixtures"
    params = {
        'league': league_id,
        'season': season,
        'from': date_from,
        'to': date_to
    }
    
    try:
        print(f"  Fetching fixtures for {LEAGUE_IDS.get(league_id)}...")
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        if data['response']:
            print(f"  ✅ Found {len(data['response'])} upcoming fixtures")
            return data['response']
        else:
            print(f"  ⚠️  No upcoming fixtures found")
            return []
            
    except Exception as e:
        print(f"  ❌ Error fetching fixtures: {e}")
        return []

def fetch_odds_for_fixture(fixture_id):
    """Fetch betting odds for a specific fixture."""
    
    headers = {
        'x-rapidapi-host': 'v3.football.api-sports.io',
        'x-rapidapi-key': API_KEY
    }
    
    url = f"{BASE_URL}/odds"
    params = {
        'fixture': fixture_id,
        'bookmaker': 2  # Bet365
    }
    
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        if data['response'] and len(data['response']) > 0:
            # Extract 1X2 odds (Match Winner)
            for bet in data['response'][0]['bookmakers'][0]['bets']:
                if bet['name'] == 'Match Winner':
                    odds = {}
                    for value in bet['values']:
                        if value['value'] == 'Home':
                            odds['home'] = float(value['odd'])
                        elif value['value'] == 'Draw':
                            odds['draw'] = float(value['odd'])
                        elif value['value'] == 'Away':
                            odds['away'] = float(value['odd'])
                    return odds
        return None
        
    except Exception as e:
        print(f"    ⚠️  Could not fetch odds: {e}")
        return None

def import_upcoming_matches():
    """Import upcoming matches with odds from API-Football."""
    
    session = SyncSessionLocal()
    
    print("="*70)
    print("🔄 AUTOMATIC MATCH & ODDS INGESTION")
    print("="*70)
    
    try:
        total_imported = 0
        
        for league_id in LEAGUE_IDS.keys():
            fixtures = fetch_upcoming_fixtures(league_id)
            
            for fixture in fixtures:
                # Check if match already exists
                existing = session.query(Match).filter(
                    Match.api_id == fixture['fixture']['id']
                ).first()
                
                if existing:
                    continue
                
                # Get team IDs
                home_team_name = fixture['teams']['home']['name']
                away_team_name = fixture['teams']['away']['name']
                
                # Find or create teams
                home_team = session.query(Team).filter(Team.name == home_team_name).first()
                away_team = session.query(Team).filter(Team.name == away_team_name).first()
                
                if not home_team or not away_team:
                    continue
                
                # Create match
                match_date = datetime.fromisoformat(fixture['fixture']['date'].replace('Z', '+00:00'))
                
                match = Match(
                    api_id=fixture['fixture']['id'],
                    league_id=league_id,
                    date=match_date,
                    home_team_id=home_team.id,
                    away_team_id=away_team.id,
                    match_importance=7.0  # Default
                )
                session.add(match)
                session.flush()
                
                # Fetch and save odds
                print(f"    {home_team_name} vs {away_team_name}")
                odds_data = fetch_odds_for_fixture(fixture['fixture']['id'])
                
                if odds_data:
                    odds = Odds(
                        match_id=match.id,
                        bookmaker='Bet365',
                        home_win=odds_data.get('home'),
                        draw=odds_data.get('draw'),
                        away_win=odds_data.get('away')
                    )
                    session.add(odds)
                    print(f"      Odds: {odds_data.get('home'):.2f} / {odds_data.get('draw'):.2f} / {odds_data.get('away'):.2f}")
                
                total_imported += 1
                sleep(1)  # Rate limiting
        
        session.commit()
        
        print(f"\n{'='*70}")
        print(f"✅ IMPORT COMPLETE")
        print(f"{'='*70}")
        print(f"   Total new fixtures: {total_imported}")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    import_upcoming_matches()

#!/usr/bin/env python3
"""
Derby Match Detection Script
Marks derby matches (local rivalries) in the database.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match, Team
from sqlalchemy import and_

# Known derby matches (rivalries)
KNOWN_DERBIES = {
    # England - Premier League
    ('Arsenal', 'Tottenham'), ('Tottenham', 'Arsenal'),  # North London Derby
    ('Man United', 'Man City'), ('Man City', 'Man United'),  # Manchester Derby
    ('Man United', 'Liverpool'), ('Liverpool', 'Man United'),  # North West Derby
    ('Liverpool', 'Everton'), ('Everton', 'Liverpool'),  # Merseyside Derby
    ('Chelsea', 'Arsenal'), ('Arsenal', 'Chelsea'),  # London Derby
    ('Chelsea', 'Tottenham'), ('Tottenham', 'Chelsea'),  # London Derby
    ('Chelsea', 'West Ham'), ('West Ham', 'Chelsea'),  # London Derby
    ('Arsenal', 'West Ham'), ('West Ham', 'Arsenal'),  # London Derby
    ('Tottenham', 'West Ham'), ('West Ham', 'Tottenham'),  # London Derby
    ('Fulham', 'Chelsea'), ('Chelsea', 'Fulham'),  # London Derby
    ('Crystal Palace', 'Brighton'), ('Brighton', 'Crystal Palace'),  # M23 Derby
    
    # Spain - La Liga
    ('Real Madrid', 'Barcelona'), ('Barcelona', 'Real Madrid'),  # El Clásico
    ('Real Madrid', 'Ath Madrid'), ('Ath Madrid', 'Real Madrid'),  # Madrid Derby
    ('Barcelona', 'Espanyol'), ('Espanyol', 'Barcelona'),  # Barcelona Derby
    ('Sevilla', 'Real Betis'), ('Real Betis', 'Sevilla'),  # Seville Derby
    ('Valencia', 'Levante'), ('Levante', 'Valencia'),  # Valencia Derby
    ('Ath Bilbao', 'Real Sociedad'), ('Real Sociedad', 'Ath Bilbao'),  # Basque Derby
    
    # Germany - Bundesliga
    ('Bayern Munich', 'Dortmund'), ('Dortmund', 'Bayern Munich'),  # Der Klassiker
    ('Schalke 04', 'Dortmund'), ('Dortmund', 'Schalke 04'),  # Revierderby
    ('Bayern Munich', 'FC Koln'), ('FC Koln', 'Bayern Munich'),
    ('Hertha', 'Union Berlin'), ('Union Berlin', 'Hertha'),  # Berlin Derby
    
    # Italy - Serie A
    ('AC Milan', 'Inter'), ('Inter', 'AC Milan'),  # Derby della Madonnina
    ('Roma', 'Lazio'), ('Lazio', 'Roma'),  # Derby della Capitale
    ('Juventus', 'Torino'), ('Torino', 'Juventus'),  # Derby della Mole
    ('Genoa', 'Sampdoria'), ('Sampdoria', 'Genoa'),  # Derby della Lanterna
    ('Napoli', 'Roma'), ('Roma', 'Napoli'),  # Derby del Sole
    ('AC Milan', 'Juventus'), ('Juventus', 'AC Milan'),  # Derby d'Italia (historic)
    ('Inter', 'Juventus'), ('Juventus', 'Inter'),  # Derby d'Italia
    
    # France - Ligue 1
    ('Paris SG', 'Marseille'), ('Marseille', 'Paris SG'),  # Le Classique
    ('Lyon', 'Marseille'), ('Marseille', 'Lyon'),  # Choc des Olympiens
    ('Lyon', 'Saint-Etienne'), ('Saint-Etienne', 'Lyon'),  # Rhône Derby
    ('Lyon', 'St Etienne'), ('St Etienne', 'Lyon'),  # Rhône Derby (alternate name)
    ('Paris SG', 'Lyon'), ('Lyon', 'Paris SG'),
}

def detect_derbies():
    """Mark derby matches in the database."""
    session = SyncSessionLocal()
    
    try:
        print("🏟️  Derby Detection Starting...")
        print(f"   Known rivalries: {len(KNOWN_DERBIES) // 2}\n")
        
        # Get all matches
        matches = session.query(Match).all()
        print(f"Processing {len(matches)} matches...\n")
        
        derby_count = 0
        
        for match in matches:
            # Get team names
            home_team = session.query(Team).filter(Team.id == match.home_team_id).first()
            away_team = session.query(Team).filter(Team.id == match.away_team_id).first()
            
            if not home_team or not away_team:
                continue
            
            # Check if it's a known derby
            if (home_team.name, away_team.name) in KNOWN_DERBIES:
                match.is_derby = True
                derby_count += 1
                
                if derby_count <= 10:  # Show first 10
                    print(f"  ⚽ {home_team.name} vs {away_team.name} - DERBY")
        
        session.commit()
        
        print(f"\n{'='*70}")
        print(f"✅ Derby Detection Complete")
        print(f"{'='*70}")
        print(f"   Total derbies found: {derby_count}")
        print(f"   Coverage: {derby_count}/{len(matches)} ({100*derby_count/len(matches):.1f}%)")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    detect_derbies()

#!/usr/bin/env python3
"""
Match Importance Calculator
Assigns importance score (1-10) to each match based on:
- Derby status (high)
- Season timing (recent matches weighted higher)
- Match recency (2024-25 = highest priority)
"""

import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match

def calculate_importance():
    """Calculate and assign importance scores to all matches."""
    session = SyncSessionLocal()
    
    try:
        print("📊 Match Importance Calculator")
        print("="*70)
        
        matches = session.query(Match).all()
        print(f"Processing {len(matches)} matches...\n")
        
        updated = 0
        importance_distribution = {i: 0 for i in range(1, 11)}
        
        for match in matches:
            importance = 5  # Base importance (medium)
            
            # Factor 1: Derby matches (high priority)
            if match.is_derby:
                importance = 9
            
            # Factor 2: Season timing (end of season more important)
            month = match.date.month
            if month >= 4:  # April-May (title race, relegation battle)
                importance = min(importance + 2, 10)
            elif month <= 10:  # Early season
                importance = max(importance - 1, 1)
            
            # Factor 3: Match recency (2024-25 season highest priority)
            year = match.date.year
            if year >= 2024:
                importance = min(importance + 2, 10)
            elif year >= 2022:
                importance = min(importance + 1, 10)
            elif year <= 2016:
                importance = max(importance - 1, 1)
            
            match.match_importance = float(importance)
            importance_distribution[importance] += 1
            updated += 1
        
        session.commit()
        
        print(f"\n{'='*70}")
        print(f"✅ Importance Calculation Complete")
        print(f"{'='*70}")
        print(f"   Updated: {updated} matches\n")
        
        print("Distribution:")
        for score in range(10, 0, -1):
            count = importance_distribution[score]
            if count > 0:
                bar = '█' * int(count / 500)
                print(f"   {score:2d}: {bar} {count}")
        
        avg_importance = sum(m.match_importance for m in matches if m.match_importance) / len(matches)
        print(f"\n   Average importance: {avg_importance:.2f}")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    calculate_importance()

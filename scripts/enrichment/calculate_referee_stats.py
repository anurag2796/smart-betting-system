#!/usr/bin/env python3
"""
Referee Statistics Calculator
Calculates home bias for each referee based on historical match results.
"""

import sys
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.database import SyncSessionLocal, Match

def calculate_referee_stats():
    """Calculate referee home bias from match results."""
    session = SyncSessionLocal()
    
    try:
        print("👨‍⚖️  Referee Statistics Calculator")
        print("="*70)
        
        # Get all matches with referees
        matches = session.query(Match).filter(Match.referee.isnot(None)).all()
        print(f"Found {len(matches)} matches with referee data\n")
        
        # Group by referee
        referee_stats = defaultdict(lambda: {'total': 0, 'home_wins': 0, 'draws': 0, 'away_wins': 0})
        
        for match in matches:
            if not match.referee:
                continue
                
            referee_stats[match.referee]['total'] += 1
            
            if match.full_time_result == 'H':
                referee_stats[match.referee]['home_wins'] += 1
            elif match.full_time_result == 'D':
                referee_stats[match.referee]['draws'] += 1
            elif match.full_time_result == 'A':
                referee_stats[match.referee]['away_wins'] += 1
        
        # Calculate league average home win rate
        total_matches = sum(s['total'] for s in referee_stats.values())
        total_home_wins = sum(s['home_wins'] for s in referee_stats.values())
        league_avg_home_rate = total_home_wins / total_matches if total_matches > 0 else 0.46
        
        print(f"League average home win rate: {league_avg_home_rate:.3f}\n")
        
        # Calculate bias for each referee
        referee_bias = {}
        for referee, stats in referee_stats.items():
            if stats['total'] >= 10:  # Minimum 10 matches for statistical significance
                home_rate = stats['home_wins'] / stats['total']
                bias = home_rate - league_avg_home_rate
                referee_bias[referee] = bias
        
        print(f"Calculated bias for {len(referee_bias)} referees\n")
        
        # Update matches with referee bias
        updated = 0
        for match in matches:
            if match.referee in referee_bias:
                match.referee_home_bias = float(referee_bias[match.referee])
                updated += 1
        
        session.commit()
        
        # Show top biased referees
        print("Top 10 Home-Biased Referees:")
        sorted_refs = sorted(referee_bias.items(), key=lambda x: x[1], reverse=True)[:10]
        for ref, bias in sorted_refs:
            stats = referee_stats[ref]
            print(f"  {ref:20s}: {bias:+.3f} ({stats['home_wins']}/{stats['total']} home wins)")
        
        print(f"\n{'='*70}")
        print(f"✅ Referee Statistics Complete")
        print(f"{'='*70}")
        print(f"   Referees analyzed: {len(referee_bias)}")
        print(f"   Matches updated: {updated}")
        
    except Exception as e:
        session.rollback()
        print(f"❌ Error: {e}")
        raise
    finally:
        session.close()

if __name__ == "__main__":
    calculate_referee_stats()

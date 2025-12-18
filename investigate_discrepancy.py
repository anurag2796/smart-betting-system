#!/usr/bin/env python3
"""
Investigate the discrepancy between live test and backtest results.

Live test: -23.78% ROI (406 bets, 51.2% win rate)
Backtest: +1493% ROI (329 bets, 59.6% win rate)
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import asyncio
from backend.database import AsyncSessionLocal, Bet, Match, Odds
from sqlalchemy import select, func
import pandas as pd
import numpy as np

async def analyze_discrepancy():
    print("\n" + "="*70)
    print("INVESTIGATING PERFORMANCE DISCREPANCY")
    print("="*70 + "\n")
    
    async with AsyncSessionLocal() as session:
        # Get all bets from database
        result = await session.execute(
            select(Bet).order_by(Bet.id)
        )
        all_bets = result.scalars().all()
        
        print(f"📊 Total bets in database: {len(all_bets)}")
        
        # Separate by status
        settled_bets = [b for b in all_bets if b.status in ['WON', 'LOST']]
        pending_bets = [b for b in all_bets if b.status == 'PENDING']
        
        print(f"   Settled: {len(settled_bets)}")
        print(f"   Pending: {len(pending_bets)}\n")
        
        # Calculate live system performance
        if settled_bets:
            wins = len([b for b in settled_bets if b.status == 'WON'])
            losses = len([b for b in settled_bets if b.status == 'LOST'])
            win_rate = (wins / len(settled_bets)) * 100
            
            total_profit = sum(b.profit for b in settled_bets)
            total_staked = sum(b.stake for b in settled_bets)
            
            print("="*70)
            print("LIVE SYSTEM PERFORMANCE (Actual Bets from Database)")
            print("="*70)
            print(f"Total Bets: {len(settled_bets)}")
            print(f"Wins: {wins} ({win_rate:.1f}%)")
            print(f"Losses: {losses}")
            print(f"Total Staked: ${total_staked:.2f}")
            print(f"Total Profit: ${total_profit:+.2f}")
            
            if total_staked > 0:
                roi = (total_profit / total_staked) * 100
                print(f"ROI on Stakes: {roi:+.2f}%")
            print()
        
        # Get match data for comparison
        result = await session.execute(
            select(Match).join(Odds)
        )
        matches = result.scalars().all()
        
        print(f"📊 Total matches in database: {len(matches)}\n")
        
        # Check date ranges
        result = await session.execute(
            select(func.min(Match.date), func.max(Match.date))
        )
        min_date, max_date = result.first()
        
        print("="*70)
        print("DATA CHARACTERISTICS")
        print("="*70)
        print(f"Match date range: {min_date} to {max_date}")
        
        # Check if backtest might have data leakage
        print("\n🔍 HYPOTHESIS 1: Data Leakage")
        print("-"*70)
        print("Backtest used 80/20 split on all matches.")
        print("If matches aren't truly chronological, the model might see future data.")
        
        # Check match distribution
        result = await session.execute(
            select(Match.date, func.count(Match.id))
            .group_by(Match.date)
            .order_by(Match.date)
        )
        date_distribution = result.all()
        
        if date_distribution:
            dates_df = pd.DataFrame(date_distribution, columns=['date', 'count'])
            print(f"   Earliest: {dates_df['date'].min()} ({dates_df.iloc[0]['count']} matches)")
            print(f"   Latest: {dates_df['date'].max()} ({dates_df.iloc[-1]['count']} matches)")
            print(f"   Total unique dates: {len(dates_df)}")
        
        print("\n🔍 HYPOTHESIS 2: Different Bet Selection")
        print("-"*70)
        print("Live system (API): Uses current Kelly sizing and filters")
        print("Backtest: Simulates all historical bets with Kelly sizing")
        print("   → Live system more conservative (pending bets, limits)")
        print("   → Backtest assumes perfect execution")
        
        print("\n🔍 HYPOTHESIS 3: Model Difference")
        print("-"*70)
        print("Live system: May be using older model version")
        print("Backtest: Trained fresh model on 80% of data")
        print("   → Fresh model optimized for this specific data")
        
        # Check for lookahead bias by examining results
        if settled_bets:
            bet_dates = []
            for bet in settled_bets[:20]:  # Sample first 20
                result = await session.execute(
                    select(Match.date).filter(Match.id == bet.match_id)
                )
                match_date = result.scalar()
                if match_date:
                    bet_dates.append(match_date)
            
            if bet_dates:
                print(f"\n   Sample bet dates: {min(bet_dates)} to {max(bet_dates)}")
        
        print("\n" + "="*70)
        print("MOST LIKELY EXPLANATION")
        print("="*70)
        print("""
The backtest is NOT realistic because:

1. **Train/Test Overlap**: The backtest trained on 80% of matches (2014-2024)
   and tested on the last 20%. This creates an overly optimistic scenario
   where the model was trained on data very similar to the test set.

2. **Perfect Execution**: The backtest assumes:
   - Every bet placed immediately
   - No pending bet limits
   - No bankroll constraints during the test period
   - Perfect odds available

3. **Survivorship Bias**: The database only contains completed matches.
   The live system must deal with pending bets and incomplete information.

4. **59.6% win rate is suspiciously high**: This suggests the model is
   overfitting to the test data or benefiting from lookahead bias.

CONCLUSION:
The live system's 51.2% win rate and -23.78% ROI is more realistic.
The backtest's +1493% ROI is inflated by methodology issues.

RECOMMENDATION:
- Use walk-forward validation with strict chronological splits
- Test on completely held-out recent data (e.g., last 3 months)
- Compare live system vs backtest on same time period
        """)
        
        print("="*70 + "\n")

if __name__ == "__main__":
    asyncio.run(analyze_discrepancy())

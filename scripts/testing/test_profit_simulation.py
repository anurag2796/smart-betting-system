#!/usr/bin/env python3
"""
Profit simulation test for Smart Bets betting engine.
Tests if the system generates profit with a $10,000 starting bankroll.
"""

import asyncio
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

async def run_profit_test():
    """Run a simulation to test profitability"""
    print("\n" + "="*70)
    print("SMART BETS - PROFIT SIMULATION TEST")
    print("="*70)
    print(f"Starting Bankroll: $10,000.00")
    print("="*70 + "\n")
    
    from backend.database import AsyncSessionLocal, Wallet, Bet, Match
    from backend.betting_engine import find_and_place_bets, settle_bets
    from sqlalchemy import select, func
    
    async with AsyncSessionLocal() as session:
        # Reset wallet to $10,000
        result = await session.execute(select(Wallet))
        wallet = result.scalars().first()
        
        if not wallet:
            from backend.database import Wallet
            wallet = Wallet(balance=10000.0)
            session.add(wallet)
        else:
            wallet.balance = 10000.0
        
        await session.commit()
        
        print(f"✅ Wallet initialized: ${wallet.balance:.2f}\n")
        
        # Check available matches
        result = await session.execute(select(func.count(Match.id)))
        match_count = result.scalar()
        print(f"📊 Available matches in database: {match_count}\n")
        
        if match_count == 0:
            print("❌ No matches found in database!")
            print("💡 You need to run the data ingestion first:")
            print("   python3 -m backend.ingestion")
            return
        
        # Check pending bets
        result = await session.execute(
            select(func.count(Bet.id)).filter(Bet.status == "PENDING")
        )
        pending_count = result.scalar()
        print(f"⏳ Current pending bets: {pending_count}\n")
    
    # Run betting engine
    print("🎲 Running betting engine...\n")
    try:
        await find_and_place_bets()
    except Exception as e:
        print(f"⚠️  Error during bet placement: {e}")
        import traceback
        traceback.print_exc()
    
    # Settle any bets that have results
    print("\n💰 Settling completed bets...\n")
    try:
        await settle_bets()
    except Exception as e:
        print(f"⚠️  Error during settlement: {e}")
    
    # Check final state
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(Wallet))
        wallet = result.scalars().first()
        
        # Get bet statistics
        result = await session.execute(
            select(func.count(Bet.id)).filter(Bet.status == "PENDING")
        )
        pending = result.scalar()
        
        result = await session.execute(
            select(func.count(Bet.id)).filter(Bet.status == "WON")
        )
        won = result.scalar()
        
        result = await session.execute(
            select(func.count(Bet.id)).filter(Bet.status == "LOST")
        )
        lost = result.scalar()
        
        result = await session.execute(
            select(func.sum(Bet.profit)).filter(Bet.status.in_(["WON", "LOST"]))
        )
        total_profit = result.scalar() or 0.0
        
        result = await session.execute(
            select(func.sum(Bet.stake)).filter(Bet.status == "PENDING")
        )
        staked_pending = result.scalar() or 0.0
        
        print("\n" + "="*70)
        print("SIMULATION RESULTS")
        print("="*70)
        print(f"💰 Current Balance: ${wallet.balance:.2f}")
        print(f"💵 Staked (Pending): ${staked_pending:.2f}")
        print(f"💎 Total Value: ${wallet.balance + staked_pending:.2f}")
        print()
        print(f"📊 Bets Placed: {pending + won + lost}")
        print(f"   ✅ Won: {won}")
        print(f"   ❌ Lost: {lost}")
        print(f"   ⏳ Pending: {pending}")
        print()
        
        if won + lost > 0:
            win_rate = (won / (won + lost)) * 100
            print(f"🎯 Win Rate: {win_rate:.1f}%")
        
        profit_loss = (wallet.balance + staked_pending) - 10000.0
        roi = (profit_loss / 10000.0) * 100
        
        print(f"💰 Profit/Loss: ${profit_loss:+.2f}")
        print(f"📈 ROI: {roi:+.2f}%")
        
        if profit_loss > 0:
            print(f"\n🎉 PROFITABLE! Generated ${profit_loss:.2f} profit")
        elif profit_loss == 0:
            print(f"\n😐 BREAK EVEN - No profit or loss")
        else:
            print(f"\n📉 LOSS - Down ${abs(profit_loss):.2f}")
        
        print("="*70 + "\n")
        
        # Show some recent bets
        result = await session.execute(
            select(Bet).order_by(Bet.id.desc()).limit(5)
        )
        recent_bets = result.scalars().all()
        
        if recent_bets:
            print("Recent Bets:")
            print("-" * 70)
            for bet in recent_bets:
                status_icon = "✅" if bet.status == "WON" else ("❌" if bet.status == "LOST" else "⏳")
                print(f"{status_icon} {bet.bet_type} @ {bet.odds_taken:.2f} | Stake: ${bet.stake:.2f} | "
                      f"Profit: ${bet.profit:+.2f} | {bet.status}")
            print()

if __name__ == "__main__":
    asyncio.run(run_profit_test())

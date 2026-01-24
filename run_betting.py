#!/usr/bin/env python3
"""
Simple Automated Betting Runner

Runs betting cycle on a schedule using simple async/await pattern.
"""

import asyncio
import logging
from datetime import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/betting.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

async def run_betting_cycle():
    """Run one complete betting cycle"""
    from backend.betting_engine import find_and_place_bets, settle_bets
    
    logger.info("="*70)
    logger.info(f"🎲 BETTING CYCLE: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*70)
    
    try:
        # Step 1: Place new bets
        logger.info("\n💰 Placing virtual bets...")
        await find_and_place_bets()
        logger.info("✅ Betting complete")
        
        # Step 2: Settle completed bets
        logger.info("\n📊 Settling completed bets...")
        await settle_bets()
        logger.info("✅ Settlement complete")

        # Step 3: Analytics
        await update_daily_stats()
        
        logger.info("\n" + "="*70)
        logger.info("✅ CYCLE COMPLETE")
        logger.info("="*70 + "\n")
        
    except Exception as e:
        logger.error(f"❌ Error in betting cycle: {e}")
        import traceback
        traceback.print_exc()

    except Exception as e:
        logger.error(f"❌ Error in betting cycle: {e}")
        import traceback
        traceback.print_exc()

async def update_daily_stats():
    """Calculate and store daily statistics"""
    from backend.database import AsyncSessionLocal, Bet, DailyStats, Wallet
    from sqlalchemy import select, func
    from datetime import datetime, date, time
    
    logger.info("📈 Updating daily analytics...")
    
    async with AsyncSessionLocal() as session:
        try:
            today = date.today()
            today_start = datetime.combine(today, time.min)
            today_end = datetime.combine(today, time.max)
            
            # 1. Total Bets Today
            # We count bets placed OR settled today? Usually bets settled today matters for P&L.
            # But let's track activity (placed) and results (settled) separately?
            # For simplicity, let's look at bets PLACED today for volume
            stmt_vol = select(func.count(Bet.id)).where(Bet.placed_at >= today_start)
            result_vol = await session.execute(stmt_vol)
            total_bets = result_vol.scalar() or 0
            
            # 2. Daily Profit (Sum of profit for bets settled today... or just all bets with profit updated today?)
            # Our Bet model doesn't have settled_at. Let's approximate using status='WON'/'LOST' and placed_at for now,
            # OR we assume run_betting runs daily.
            # Ideally we add settled_at to Bet model. but for now let's sum profit of all bets placed today (intraday)?
            # better: sum profit of all bets where status != PENDING.
            # Actually, without settled_at, daily profit is hard to attribute EXACTLY to today if using placed_at.
            # Let's use placed_at for now.
            stmt_profit = select(func.sum(Bet.profit)).where(Bet.placed_at >= today_start)
            result_profit = await session.execute(stmt_profit)
            daily_profit = result_profit.scalar() or 0.0
            
            # 3. Bankroll
            # Get latest wallet balance
            stmt_wallet = select(Wallet).order_by(Wallet.updated_at.desc()).limit(1)
            result_wallet = await session.execute(stmt_wallet)
            wallet = result_wallet.scalars().first()
            current_bankroll = wallet.balance if wallet else 1000.0
            
            # 4. ROI (Profit / Staked)
            stmt_stake = select(func.sum(Bet.stake)).where(Bet.placed_at >= today_start)
            result_stake = await session.execute(stmt_stake)
            total_staked = result_stake.scalar() or 0.0
            
            roi = (daily_profit / total_staked * 100) if total_staked > 0 else 0.0
            
            # Update or Insert DailyStats
            # Check if exists
            stmt_stats = select(DailyStats).where(DailyStats.date == today_start)
            result_stats = await session.execute(stmt_stats)
            daily_stat = result_stats.scalars().first()
            
            if not daily_stat:
                daily_stat = DailyStats(date=today_start)
                session.add(daily_stat)
            
            daily_stat.total_bets = total_bets
            daily_stat.daily_profit = daily_profit
            daily_stat.bankroll = current_bankroll
            daily_stat.roi = roi
            
            await session.commit()
            logger.info(f"✅ Daily Stats Updated: Bets={total_bets}, Profit={daily_profit:.2f}, ROI={roi:.2f}%")
            
        except Exception as e:
            logger.error(f"⚠️ Error updating daily stats: {e}")

async def main():
    """Main loop - runs betting cycle every 6 hours"""
    print("""
    ╔══════════════════════════════════════════════════════════╗
    ║         SMART BETS - Automated Virtual Betting          ║
    ║                                                          ║
    ║  Status: RUNNING                                         ║
    ║  Interval: Every 6 hours                                 ║
    ║  Press Ctrl+C to stop                                    ║
    ╚══════════════════════════════════════════════════════════╝
    """)
    
    logger.info("🚀 Starting automated betting system...")
    
    # Run immediately on startup
    logger.info("Running immediate startup cycle...")
    await run_betting_cycle()
    
    cycle_num = 1
    
    try:
        while True:
            # Wait 6 hours
            logger.info(f"\n⏰ Waiting 6 hours until next cycle...")
            await asyncio.sleep(6 * 3600)  # 6 hours in seconds
            
            # Run betting cycle
            cycle_num += 1
            logger.info(f"\n🔄 Starting cycle #{cycle_num}")
            await run_betting_cycle()
            
    except KeyboardInterrupt:
        logger.info("\n\n🛑 Shutting down gracefully...")
        logger.info("👋 Goodbye!\n")

if __name__ == "__main__":
    asyncio.run(main())

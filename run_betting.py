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
        
        logger.info("\n" + "="*70)
        logger.info("✅ CYCLE COMPLETE")
        logger.info("="*70 + "\n")
        
    except Exception as e:
        logger.error(f"❌ Error in betting cycle: {e}")
        import traceback
        traceback.print_exc()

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

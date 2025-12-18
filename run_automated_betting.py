#!/usr/bin/env python3
"""
Automated Betting Scheduler

Runs the complete betting cycle automatically:
1. Fetch new matches from API
2. Place virtual bets on value opportunities  
3. Settle completed bets
4. Update performance metrics

Runs every 6 hours by default (configurable).
"""

import asyncio
import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from backend.betting_engine import find_and_place_bets, settle_bets
from backend.ingestion_scheduler import ingest_upcoming_matches

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/scheduler.log'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)

# Statistics tracking
stats = {
    'cycles_run': 0,
    'total_bets_placed': 0,
    'total_bets_settled': 0,
    'last_run': None,
    'errors': 0
}

async def run_betting_cycle():
    """
    Complete betting cycle: fetch → bet → settle
    """
    cycle_start = datetime.now()
    logger.info("="*70)
    logger.info(f"🎲 BETTING CYCLE STARTED: {cycle_start.strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("="*70)
    
    try:
        # Step 1: Fetch new matches from API
        logger.info("\n📥 STEP 1: Fetching upcoming matches...")
        try:
            await ingest_upcoming_matches()
            logger.info("✅ Match ingestion complete")
        except Exception as e:
            logger.warning(f"⚠️ Match ingestion failed: {e}")
            logger.info("Continuing with existing matches...")
        
        # Step 2: Place bets on value opportunities
        logger.info("\n💰 STEP 2: Analyzing matches and placing bets...")
        try:
            await find_and_place_bets()
            logger.info("✅ Bet placement complete")
            stats['total_bets_placed'] += 1
        except Exception as e:
            logger.error(f"❌ Bet placement failed: {e}")
            stats['errors'] += 1
        
        # Step 3: Settle completed bets
        logger.info("\n📊 STEP 3: Settling completed bets...")
        try:
            await settle_bets()
            logger.info("✅ Bet settlement complete")
            stats['total_bets_settled'] += 1
        except Exception as e:
            logger.error(f"❌ Bet settlement failed: {e}")
            stats['errors'] += 1
        
        # Update statistics
        stats['cycles_run'] += 1
        stats['last_run'] = cycle_start
        
        cycle_end = datetime.now()
        duration = (cycle_end - cycle_start).total_seconds()
        
        logger.info("\n" + "="*70)
        logger.info(f"✅ CYCLE COMPLETE - Duration: {duration:.1f}s")
        logger.info(f"📊 Total Cycles Run: {stats['cycles_run']}")
        logger.info(f"📊 Total Errors: {stats['errors']}")
        logger.info("="*70 + "\n")
        
    except Exception as e:
        logger.error(f"💥 CRITICAL ERROR in betting cycle: {e}")
        import traceback
        traceback.print_exc()
        stats['errors'] += 1

def print_startup_banner():
    """Display startup information"""
    banner = """
    ╔══════════════════════════════════════════════════════════╗
    ║                                                          ║
    ║         SMART BETS - Automated Betting Scheduler        ║
    ║                                                          ║
    ║  Status: ACTIVE                                          ║
    ║  Mode: Virtual Betting Simulation                        ║
    ║  Interval: Every 6 hours                                 ║
    ║                                                          ║
    ╚══════════════════════════════════════════════════════════╝
    """
    print(banner)
    logger.info("Automated scheduler initialized")
    logger.info("Press Ctrl+C to stop")

async def run_immediate_cycle():
    """Run one cycle immediately on startup"""
    logger.info("\n🚀 Running immediate startup cycle...")
    await run_betting_cycle()

def main():
    """Main entry point"""
    print_startup_banner()
    
    # Create scheduler
    scheduler = AsyncIOScheduler()
    
    # Schedule betting cycle every 6 hours
    scheduler.add_job(
        run_betting_cycle,
        trigger=IntervalTrigger(hours=6),
        id='betting_cycle',
        name='Betting Cycle (Fetch → Bet → Settle)',
        replace_existing=True
    )
    
    logger.info("✅ Scheduled: Betting cycle every 6 hours")
    logger.info(f"⏰ Next run: In 6 hours from now")
    
    # Start scheduler
    scheduler.start()
    logger.info("🟢 Scheduler started")
    
    # Run immediate cycle on startup
    loop = asyncio.get_event_loop()
    loop.run_until_complete(run_immediate_cycle())
    
    try:
        # Keep running
        logger.info("\n✅ System running... (Ctrl+C to stop)\n")
        asyncio.get_event_loop().run_forever()
        
    except (KeyboardInterrupt, SystemExit):
        logger.info("\n\n🛑 Shutdown signal received")
        scheduler.shutdown()
        logger.info("✅ Scheduler stopped gracefully")
        logger.info(f"📊 Final Stats:")
        logger.info(f"   Cycles Run: {stats['cycles_run']}")
        logger.info(f"   Total Errors: {stats['errors']}")
        logger.info(f"   Last Run: {stats['last_run']}")
        logger.info("\n👋 Goodbye!\n")

if __name__ == "__main__":
    main()

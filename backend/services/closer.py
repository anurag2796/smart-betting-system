import asyncio
import logging
import os
from datetime import timedelta
from sqlalchemy import select, and_
from backend.database import AsyncSessionLocal, Bet, Match, OddsHistory

# Need to ensure pythonpath is set if running standalone
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("closer")

class CLVTracker:
    def __init__(self):
        pass

    async def start(self):
        logger.info("Starting CLV Tracker Service...")
        try:
            while True:
                await self.process_clv()
                await asyncio.sleep(3600) # Run every hour
        except asyncio.CancelledError:
            logger.info("CLV Tracker stopping...")

    async def process_clv(self):
        async with AsyncSessionLocal() as session:
            # Find bets without CLV that are for matches in the past
            # (assuming match.date is kickoff)
            # Actually, we can check all bets where closing_odds is null
            
            # Join Match to check date
            stmt = select(Bet, Match).join(Match).where(
                and_(
                    Bet.closing_odds.is_(None),
                    Match.full_time_result.isnot(None) # Match finished
                )
            )
            
            result = await session.execute(stmt)
            rows = result.unique().all() # list of (Bet, Match) tuples
            
            for bet, match in rows:
                # Find OddsHistory closest to match.date
                # Ideally, simple query: order by timestamp desc, limit 1 where timestamp <= match.date
                stmt_hist = select(OddsHistory).where(
                    and_(
                        OddsHistory.match_id == match.id,
                        OddsHistory.timestamp <= match.date
                    )
                ).order_by(OddsHistory.timestamp.desc()).limit(1)
                
                res_hist = await session.execute(stmt_hist)
                closing_line = res_hist.scalars().first()
                
                if closing_line:
                    # Get correct odds based on bet selection
                    c_odds = 0.0
                    if bet.bet_type == 'H' or bet.bet_type == match.home_team.name: # Flexible check
                        c_odds = closing_line.home_win
                    elif bet.bet_type == 'D' or bet.bet_type == 'Draw':
                        c_odds = closing_line.draw
                    elif bet.bet_type == 'A' or bet.bet_type == match.away_team.name:
                        c_odds = closing_line.away_win
                        
                    if c_odds > 0:
                        bet.closing_odds = c_odds
                        # CLV formula: (taken_odds / closing_odds) - 1
                        # If I took 2.0 and it closed 1.8. (2.0/1.8)-1 = +11% CLV. Good.
                        # If I took 1.8 and it closed 2.0. (1.8/2.0)-1 = -10% CLV. Bad.
                        bet.clv = (bet.odds_taken / c_odds) - 1
                        logger.info(f"Updated CLV for Bet {bet.id}: {bet.clv:.4f}")
            
            await session.commit()

if __name__ == "__main__":
    tracker = CLVTracker()
    try:
        asyncio.run(tracker.start())
    except KeyboardInterrupt:
        pass

"""
Bet Settlement Script - Automatically settle bets when matches complete
"""
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, update
from datetime import datetime
import logging

from backend.database import AsyncSessionLocal, Match

logger = logging.getLogger(__name__)

async def settle_completed_bets():
    """
    Settle all pending bets for matches that have completed.
    
    Steps:
    1. Find all pending bets with completed matches
    2. Determine bet result (WON/LOST/VOID)
    3. Calculate profit/loss
    4. Update automated_bets table
    5. Update wallet balance
    """
    async with AsyncSessionLocal() as db:
        # Find pending bets with completed matches
        query = text("""
            SELECT ab.id, ab.match_id, ab.selected_outcome, ab.stake, ab.odds, ab.bankroll_before,
                   m.home_score, m.away_score, m.full_time_result
            FROM automated_bets ab
            JOIN matches m ON ab.match_id = m.id
            WHERE ab.result IS NULL 
              AND m.full_time_result IS NOT NULL
        """)
        
        result = await db.execute(query)
        pending_bets = result.fetchall()
        
        if not pending_bets:
            logger.info("No bets to settle")
            return{"settled": 0, "total_profit": 0}
        
        settled_count = 0
        total_profit = 0.0
        total_payout = 0.0  # the stake left the wallet at placement, so only the return goes back in
        
        for bet in pending_bets:
            bet_id, match_id, selection, stake, odds, bankroll_before, home_score, away_score, ft_result = bet
            
            # Determine if bet won
            bet_result = "LOST"
            profit = -stake  # Default: lost stake
            
            if selection == ft_result:
                # Bet won!
                bet_result = "WON"
                profit = (stake * odds) - stake  # Profit = (stake × odds) - stake
            elif ft_result == "VOID":
                # Match voided (rare)
                bet_result = "VOID"
                profit = 0  # Stake returned
            
            # Update bet record
            update_sql = text("""
                UPDATE automated_bets 
                SET result = :result,
                    profit = :profit,
                    settled_at = :settled_at,
                    bankroll_after = :bankroll_after
                WHERE id = :bet_id
            """)
            
            await db.execute(update_sql, {
                'result': bet_result,
                'profit': profit,
                'settled_at': datetime.now(),
                'bankroll_after': bankroll_before + profit,
                'bet_id': bet_id
            })
            
            settled_count += 1
            total_profit += profit
            total_payout += stake + profit
            
            logger.info(f"Settled bet {bet_id}: {bet_result}, profit ${profit:.2f}")
        
        # Update wallet balance
        from backend.database import Wallet
        wallet_query = select(Wallet).where(Wallet.owner == "User")
        wallet_result = await db.execute(wallet_query)
        wallet = wallet_result.scalars().first()
        
        if wallet:
            wallet.balance += total_payout
            logger.info(f"Updated wallet: ${wallet.balance:.2f} (profit: ${total_profit:.2f})")
        
        await db.commit()
        
        return {
            "settled": settled_count,
            "total_profit": round(total_profit, 2),
            "new_balance": round(wallet.balance, 2) if wallet else 0
        }

async def main():
    """Run settlement"""
    result = await settle_completed_bets()
    print(f"✅ Settled {result['settled']} bets")
    print(f"   Total profit: ${result['total_profit']:.2f}")
    print(f"   New balance: ${result['new_balance']:.2f}")

if __name__ == "__main__":
    asyncio.run(main())

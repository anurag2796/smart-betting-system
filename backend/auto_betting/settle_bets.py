"""
Bet Settlement Script - Automatically settle bets when matches complete
"""
import asyncio
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, update
from datetime import datetime
import logging

from backend.database import AsyncSessionLocal, Match, Wallet

logger = logging.getLogger(__name__)

async def settle_completed_bets(db=None):
    """
    Settle all pending bets for matches that have completed.

    Steps:
    1. Find all pending bets with completed matches
    2. Determine bet result (WON/LOST/VOID)
    3. Claim each bet with a conditional update (result IS NULL), so two settles running at once
       cannot both pay the same bet
    4. Add the returns of the bets this call claimed to the wallet in one atomic update

    Without a User wallet nothing is settled and {"error": ...} is returned. Pass a session to run inside it.
    """
    if db is None:
        async with AsyncSessionLocal() as own:
            return await settle_completed_bets(own)

    wallet = (await db.execute(select(Wallet).where(Wallet.owner == "User"))).scalars().first()
    if wallet is None:
        return {"settled": 0, "total_profit": 0, "new_balance": 0, "error": "Wallet not found"}
    wallet_id = wallet.id

    # Find pending bets with completed matches
    query = text("""
        SELECT ab.id, ab.match_id, ab.selected_outcome, ab.stake, ab.odds, ab.bankroll_before,
               m.home_score, m.away_score, m.full_time_result
        FROM automated_bets ab
        JOIN matches m ON ab.match_id = m.id
        WHERE ab.result IS NULL
          AND m.full_time_result IS NOT NULL
    """)
    pending_bets = (await db.execute(query)).fetchall()

    settled_count = 0
    total_profit = 0.0
    total_payout = 0.0  # the stake left the wallet at placement, so only the return goes back in

    for bet in pending_bets:
        bet_id, match_id, selection, stake, odds, bankroll_before, home_score, away_score, ft_result = bet

        bet_result = "LOST"
        profit = -stake  # Default: lost stake
        if selection == ft_result:
            bet_result = "WON"
            profit = (stake * odds) - stake
        elif ft_result == "VOID":
            bet_result = "VOID"
            profit = 0  # Stake returned

        claimed = await db.execute(text("""
            UPDATE automated_bets
            SET result = :result, profit = :profit, settled_at = :settled_at, bankroll_after = :bankroll_after
            WHERE id = :bet_id AND result IS NULL
        """), {
            'result': bet_result,
            'profit': profit,
            'settled_at': datetime.now(),
            'bankroll_after': float(bankroll_before) + profit,
            'bet_id': bet_id
        })
        if claimed.rowcount != 1:
            continue  # another settler already took this bet

        settled_count += 1
        total_profit += profit
        total_payout += stake + profit
        logger.info(f"Settled bet {bet_id}: {bet_result}, profit ${profit:.2f}")

    if total_payout:
        from decimal import Decimal, ROUND_HALF_UP
        payout_dec = Decimal(str(total_payout)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        await db.execute(update(Wallet).where(Wallet.id == wallet_id)
                         .values(balance=Wallet.balance + payout_dec))
    await db.commit()

    new_balance = (await db.execute(select(Wallet.balance).where(Wallet.id == wallet_id))).scalar()
    return {
        "settled": settled_count,
        "total_profit": round(total_profit, 2),
        "new_balance": round(float(new_balance), 2)
    }

async def main():
    """Run settlement"""
    result = await settle_completed_bets()
    if result.get("error"):
        print(f"Nothing settled: {result['error']}")
        return
    print(f"✅ Settled {result['settled']} bets")
    print(f"   Total profit: ${result['total_profit']:.2f}")
    print(f"   New balance: ${result['new_balance']:.2f}")

if __name__ == "__main__":
    asyncio.run(main())

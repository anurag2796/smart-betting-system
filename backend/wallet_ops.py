"""Small atomic wallet/bet operations (virtual money only).

Every function runs one conditional UPDATE and reports whether it changed exactly one row, so a bet can be
claimed by only one caller and a wallet change never overwrites a concurrent one.
"""
from datetime import datetime

from sqlalchemy import update

from .database import Bet, Wallet


def owner_for(bet) -> str:
    """Manual bets are staked from, and paid to, the User wallet; everything else uses the System wallet."""
    return "User" if bet.source == "Manual" else "System"


async def claim_pending_bet(session, bet_id: int, status: str, profit: float) -> bool:
    """Move a bet from PENDING to `status`. True only for the one caller that wins; others get False."""
    res = await session.execute(
        update(Bet).where(Bet.id == bet_id, Bet.status == "PENDING")
        .values(status=status, profit=profit, settled_at=datetime.utcnow()))
    return res.rowcount == 1


async def credit_wallet(session, owner: str, amount: float) -> bool:
    """Add `amount` to the owner's wallet in one statement. False when that wallet does not exist."""
    res = await session.execute(
        update(Wallet).where(Wallet.owner == owner).values(balance=Wallet.balance + amount))
    return res.rowcount == 1

"""Small atomic wallet/bet operations and persistent paper risk controls."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select, update

from .database import Bet, RiskControl, Wallet


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _money(amount: float | Decimal) -> Decimal:
    return Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def owner_for(bet) -> str:
    """Manual bets are staked from, and paid to, the User wallet; everything else uses the System wallet."""
    return "User" if bet.source == "Manual" else "System"


async def get_risk_control(
    session,
    name: str = "default",
    initial_bankroll: float | Decimal = Decimal("10000.00"),
) -> RiskControl:
    """Fetch (or initialize) the persistent risk-control row."""
    res = await session.execute(select(RiskControl).where(RiskControl.name == name))
    rc = res.scalars().first()
    if rc is None:
        rc = RiskControl(
            name=name,
            paper_only=True,
            kill_switch_engaged=False,
            peak_bankroll=_money(initial_bankroll),
        )
        session.add(rc)
        await session.flush()
    return rc


async def check_risk_limits(session, bankroll: float | Decimal, daily_pnl: float | Decimal = 0) -> tuple[bool, str]:
    """Fail-closed risk gate checking paper-only invariant, kill-switch, daily loss cap, and drawdown."""
    bal = _money(bankroll)
    rc = await get_risk_control(session, initial_bankroll=bal)
    if not rc.paper_only:
        return False, "paper_only invariant violated"
    if rc.kill_switch_engaged:
        return False, "kill_switch_engaged"
    peak = max(_money(rc.peak_bankroll), bal)
    if peak != _money(rc.peak_bankroll):
        rc.peak_bankroll = peak
    if _money(daily_pnl) <= -_money(rc.daily_loss_cap):
        rc.kill_switch_engaged = True
        return False, "daily_loss_cap_breached"
    if peak > 0:
        dd = float((peak - bal) / peak)
        if dd >= float(rc.max_drawdown_pct):
            rc.kill_switch_engaged = True
            return False, f"max_drawdown_breached:{dd:.4f}"
    return True, "ok"


async def claim_pending_bet(session, bet_id: int, status: str, profit: float) -> bool:
    """Move a bet from PENDING to `status`. True only for the one caller that wins; others get False."""
    res = await session.execute(
        update(Bet).where(Bet.id == bet_id, Bet.status == "PENDING")
        .values(status=status, profit=profit, settled_at=_utcnow()))
    return res.rowcount == 1


async def credit_wallet(session, owner: str, amount: float | Decimal) -> bool:
    """Add `amount` to the owner's wallet atomically. False when that wallet does not exist."""
    delta = _money(amount)
    res = await session.execute(
        update(Wallet).where(Wallet.owner == owner).values(balance=Wallet.balance + delta))
    return res.rowcount == 1


async def debit_wallet(session, owner: str, amount: float | Decimal) -> bool:
    """Subtract `amount` from owner's wallet atomically only if sufficient balance exists."""
    delta = _money(amount)
    if delta <= 0:
        return False
    res = await session.execute(
        update(Wallet).where(Wallet.owner == owner, Wallet.balance >= delta)
        .values(balance=Wallet.balance - delta))
    return res.rowcount == 1

"""Regression tests for the backend audit (virtual money only)."""
import asyncio
import datetime as dt

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from backend.database import AsyncSessionLocal, Bet, Match, Odds, Team, Wallet
from backend.main import app


async def _wallets(user=1000.0, system=1000.0):
    """Reset both wallets. The User wallet is always created first so Wallet.first() stays the User wallet."""
    async with AsyncSessionLocal() as s:
        await s.execute(delete(Bet))
        for owner, bal in (("User", user), ("System", system)):
            w = (await s.execute(select(Wallet).where(Wallet.owner == owner))).scalars().first()
            if w is None:
                s.add(Wallet(owner=owner, balance=bal))
                await s.flush()
            else:
                w.balance = bal
        await s.commit()


async def _balance(owner):
    async with AsyncSessionLocal() as s:
        return (await s.execute(select(Wallet).where(Wallet.owner == owner))).scalars().first().balance


async def _match(hours_from_now=24, result=None):
    async with AsyncSessionLocal() as s:
        n = len((await s.execute(select(Team))).scalars().all())
        h, a = Team(name=f"H{n}"), Team(name=f"A{n}")
        s.add_all([h, a])
        await s.flush()
        m = Match(date=dt.datetime.utcnow() + dt.timedelta(hours=hours_from_now), home_team_id=h.id,
                  away_team_id=a.id, league_id=39, full_time_result=result)
        s.add(m)
        await s.commit()
        return m.id


def _client():
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


@pytest.mark.parametrize("stake", [-100.0, 0.0])
async def test_manual_bet_rejects_non_positive_stake(stake):
    await _wallets()
    mid = await _match()
    async with _client() as c:
        r = await c.post("/bets/manual", json={"match_id": mid, "selection": "H", "stake": stake, "odds": 2.0})
    assert r.status_code in (400, 422), r.text
    assert await _balance("User") == 1000.0


async def test_manual_bet_rejects_unknown_match_and_bad_selection():
    await _wallets()
    mid = await _match()
    async with _client() as c:
        r1 = await c.post("/bets/manual", json={"match_id": 999999, "selection": "H", "stake": 10, "odds": 2.0})
        r2 = await c.post("/bets/manual", json={"match_id": mid, "selection": "X", "stake": 10, "odds": 2.0})
        r3 = await c.post("/bets/manual", json={"match_id": mid, "selection": "H", "stake": 10, "odds": 0.5})
        listing = await c.get("/bets")
    assert [r1.status_code, r2.status_code, r3.status_code] == [404, 422, 422] or all(
        r.status_code in (400, 404, 422) for r in (r1, r2, r3))
    assert await _balance("User") == 1000.0
    assert listing.status_code == 200


async def test_manual_bets_cannot_overdraw_wallet_concurrently():
    await _wallets(user=1000.0)
    mid = await _match()
    async with _client() as c:
        rs = await asyncio.gather(*[
            c.post("/bets/manual", json={"match_id": mid, "selection": "H", "stake": 600.0, "odds": 2.0})
            for _ in range(2)])
    assert sorted(r.status_code for r in rs) == [200, 400], [r.text for r in rs]
    assert await _balance("User") == 400.0

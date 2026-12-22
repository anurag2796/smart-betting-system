"""Regression tests for the backend audit (virtual money only)."""
import asyncio
import datetime as dt

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from backend.database import (AsyncSessionLocal, AutomatedBet, Bet, Match, Odds, RiskControl, SyncSessionLocal, Team,
                              Wallet)
from backend.main import app


@pytest.fixture(autouse=True)
def _leave_database_as_found():
    """The database is shared by the whole run: put back what other tests expect (no wallets or bets, one match)."""
    yield
    with SyncSessionLocal() as s:
        for model in (AutomatedBet, Bet, Wallet, Odds, RiskControl):
            s.execute(delete(model))
        s.execute(delete(Match).where(Match.id > 1))
        s.execute(delete(Team).where(Team.id > 2))
        s.commit()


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


async def _odds(match_id, home=2.0, draw=3.2, away=3.8):
    async with AsyncSessionLocal() as s:
        s.add(Odds(match_id=match_id, bookmaker="test", home_win=home, draw=draw, away_win=away))
        await s.commit()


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
    await _odds(mid)
    async with _client() as c:
        rs = await asyncio.gather(*[
            c.post("/bets/manual", json={"match_id": mid, "selection": "H", "stake": 600.0, "odds": 2.0})
            for _ in range(2)])
    assert sorted(r.status_code for r in rs) == [200, 400], [r.text for r in rs]
    assert await _balance("User") == 400.0


async def test_engine_settles_into_the_wallet_that_owns_the_bet():
    from backend import betting_engine
    await _wallets(user=1000.0, system=1000.0)
    mid = await _match(hours_from_now=-48, result="H")
    async with AsyncSessionLocal() as s:
        s.add_all([Bet(match_id=mid, bet_type="H", stake=100, odds_taken=2.0, status="PENDING", source="System"),
                   Bet(match_id=mid, bet_type="H", stake=50, odds_taken=3.0, status="PENDING", source="Manual")])
        await s.commit()
    await betting_engine.settle_bets()
    assert await _balance("System") == 1200.0  # 100 * 2.0 returned
    assert await _balance("User") == 1150.0    # 50 * 3.0 returned


async def test_engine_stakes_from_the_system_wallet():
    from backend import betting_engine
    await _wallets(user=1000.0, system=250.0)
    async with AsyncSessionLocal() as s:
        w = await betting_engine.get_wallet(s)
    assert w.owner == "System" and w.balance == 250.0


async def test_execution_service_sizes_stakes_from_the_system_wallet(monkeypatch):
    import json
    import sys
    import types
    fake = types.ModuleType("redis")
    fake_async = types.ModuleType("redis.asyncio")
    fake_async.from_url = lambda *a, **k: types.SimpleNamespace(pubsub=lambda: None)
    fake.asyncio = fake_async
    monkeypatch.setitem(sys.modules, "redis", fake)
    monkeypatch.setitem(sys.modules, "redis.asyncio", fake_async)
    sys.modules.pop("backend.services.execution", None)
    from backend.services import execution
    await _wallets(user=100000.0, system=500.0)
    seen = []
    svc = execution.ExecutionService()
    monkeypatch.setattr(svc, "calculate_kelly", lambda bankroll, prob, odds, fraction=0.25: seen.append(bankroll) or 0.0)
    await svc.process_signal(json.dumps({"odds": 2.0, "model_prob": 0.6, "selection": "H"}))
    assert seen == [500.0]


async def test_v2_wallet_does_not_count_cancelled_bets_as_settled():
    await _wallets()
    mid = await _match()
    async with AsyncSessionLocal() as s:
        s.add_all([Bet(match_id=mid, bet_type="H", stake=10, odds_taken=2.0, status="CANCELLED", source="System"),
                   Bet(match_id=mid, bet_type="H", stake=10, odds_taken=2.0, status="WON", profit=10.0, source="System"),
                   Bet(match_id=mid, bet_type="H", stake=10, odds_taken=2.0, status="PENDING", source="System")])
        await s.commit()
    async with _client() as c:
        body = (await c.get("/api/v2/wallet")).json()
    assert (body["pending"], body["settled"], body["profit"]) == (1, 1, 10.0)


async def test_passbook_rows_are_rounded_to_cents():
    await _wallets(user=1000.0)
    mid = await _match(hours_from_now=-48, result="H")
    t0 = dt.datetime(2026, 1, 1)
    async with AsyncSessionLocal() as s:
        for i, (stake, odds, status) in enumerate([(33.33, 1.91, "WON"), (0.1, 2.0, "LOST"), (0.2, 2.0, "LOST")]):
            s.add(Bet(match_id=mid, bet_type="H", stake=stake, odds_taken=odds, status=status, source="Manual",
                      profit=stake * (odds - 1) if status == "WON" else -stake,
                      placed_at=t0 + dt.timedelta(hours=i), settled_at=t0 + dt.timedelta(hours=i, minutes=5)))
        await s.commit()
    async with _client() as c:
        rows = (await c.get("/passbook")).json()
    for r in rows:
        for k in ("debit", "credit", "balance"):
            assert r[k] == round(r[k], 2), (k, r)


async def test_cannot_cancel_a_bet_after_the_match_has_a_result():
    await _wallets(user=1000.0)
    mid = await _match(hours_from_now=-48, result="A")
    async with AsyncSessionLocal() as s:
        b = Bet(match_id=mid, bet_type="H", stake=100.0, odds_taken=2.0, status="PENDING", source="Manual")
        s.add(b)
        await s.commit()
        bet_id = b.id
    async with _client() as c:
        r = await c.post(f"/bets/{bet_id}/cancel")
    assert r.status_code == 400, r.text
    assert await _balance("User") == 1000.0


async def test_auto_run_twice_does_not_bet_the_same_match_twice(monkeypatch):
    from backend.auto_betting import routes
    await _wallets(user=1000.0)
    mid = await _match(hours_from_now=0)
    async with AsyncSessionLocal() as s:
        m = await s.get(Match, mid)
        m.date = dt.datetime.now().replace(hour=23, minute=59, second=0, microsecond=0)
        await s.commit()

    class FakeEngine:
        def generate_predictions(self, matches, bankroll):
            return [{"match_id": mid, "home_team": "H", "away_team": "A", "selected_outcome": "H",
                     "prediction_home": 0.6, "prediction_draw": 0.2, "prediction_away": 0.2, "confidence": 0.6,
                     "edge": 0.1, "expected_value": 0.2, "odds": 2.0, "stake": 30.0, "kelly_fraction": 0.25}]

    monkeypatch.setattr(routes, "PredictionEngine", FakeEngine)
    async with _client() as c:
        await c.post("/betting/auto-run")
        await c.post("/betting/auto-run")
    async with AsyncSessionLocal() as s:
        n = len((await s.execute(select(AutomatedBet).where(AutomatedBet.match_id == mid))).scalars().all())
    assert n == 1
    assert await _balance("User") == 970.0

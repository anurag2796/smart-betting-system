"""Regression tests for the leftover betting bugs (virtual money only)."""
import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from test_backend_audit import (_balance, _client, _leave_database_as_found, _match, _wallets)  # noqa: E402,F401
from backend.database import AsyncSessionLocal, Bet  # noqa: E402


def test_load_config_falls_back_to_defaults_when_the_file_cannot_be_read(monkeypatch):
    from backend import betting_engine
    monkeypatch.setattr(betting_engine.yaml, "safe_load", lambda *_: (_ for _ in ()).throw(ValueError("bad yaml")))
    cfg = betting_engine.load_config()
    for section in ("kelly_solver", "risk_management", "bet_sizing", "fpl_adjustments"):
        assert section in cfg


def test_backtest_runs_with_a_defined_session(monkeypatch):
    from backend import betting_engine
    monkeypatch.setattr("backend.ml_model.train_model_time_series", lambda cutoff: (object(), 10), raising=False)
    out = betting_engine.run_backtest()
    assert out["status"] == "Backtest Complete"


def test_backtest_leaves_the_ledger_alone_when_training_fails(monkeypatch):
    from backend import betting_engine
    monkeypatch.setattr("backend.ml_model.train_model_time_series", lambda cutoff: (None, 0), raising=False)
    assert betting_engine.run_backtest() == {"error": "Training failed or no data"}


def _fake_redis(monkeypatch):
    import types
    fake = types.ModuleType("redis")
    fake_async = types.ModuleType("redis.asyncio")
    fake_async.from_url = lambda *a, **k: types.SimpleNamespace(pubsub=lambda: None)
    fake.asyncio = fake_async
    monkeypatch.setitem(sys.modules, "redis", fake)
    monkeypatch.setitem(sys.modules, "redis.asyncio", fake_async)
    sys.modules.pop("backend.services.execution", None)
    from backend.services import execution
    return execution


async def _team_names(match_id):
    from backend.database import Match, Team
    async with AsyncSessionLocal() as s:
        m = await s.get(Match, match_id)
        return (await s.get(Team, m.home_team_id)).name, (await s.get(Team, m.away_team_id)).name


async def test_process_signal_commits_the_bet_and_the_stake(monkeypatch):
    import json
    from sqlalchemy import select
    execution = _fake_redis(monkeypatch)
    await _wallets(system=1000.0)
    mid = await _match(hours_from_now=24)
    home, _ = await _team_names(mid)
    svc = execution.ExecutionService()
    await svc.process_signal(json.dumps({"match_id": mid, "selection": home, "odds": 2.0, "model_prob": 0.6}))
    async with AsyncSessionLocal() as s:
        bets = (await s.execute(select(Bet))).scalars().all()
    assert [(b.match_id, b.bet_type, b.stake, b.odds_taken, b.status) for b in bets] == [(mid, "H", 25.0, 2.0, "PENDING")]
    assert await _balance("System") == 975.0


async def test_process_signal_for_an_unknown_match_moves_no_money(monkeypatch):
    import json
    from sqlalchemy import select
    execution = _fake_redis(monkeypatch)
    await _wallets(system=1000.0)
    svc = execution.ExecutionService()
    await svc.process_signal(json.dumps({"match_id": "abc-not-ours", "selection": "Nobody", "odds": 2.0,
                                         "model_prob": 0.6}))
    async with AsyncSessionLocal() as s:
        assert (await s.execute(select(Bet))).scalars().all() == []
    assert await _balance("System") == 1000.0


async def test_manual_bet_is_priced_from_server_odds_not_the_client_number():
    from test_backend_audit import _odds
    from sqlalchemy import select
    await _wallets(user=1000.0)
    mid = await _match()
    await _odds(mid, home=2.0, draw=3.0, away=4.0)
    async with _client() as c:
        r = await c.post("/bets/manual", json={"match_id": mid, "selection": "A", "stake": 10, "odds": 99.0})
    assert r.status_code == 200, r.text
    assert r.json()["odds"] == 4.0
    async with AsyncSessionLocal() as s:
        bet = (await s.execute(select(Bet))).scalars().one()
    assert bet.odds_taken == 4.0


async def test_manual_bet_without_server_odds_is_refused_and_costs_nothing():
    await _wallets(user=1000.0)
    mid = await _match()
    async with _client() as c:
        r = await c.post("/bets/manual", json={"match_id": mid, "selection": "H", "stake": 10, "odds": 5.0})
    assert r.status_code == 400, r.text
    assert await _balance("User") == 1000.0


@pytest.mark.parametrize("override", [
    '"odds": NaN', '"odds": Infinity', '"odds": "2.0"', '"odds": 1.0', '"odds": 0.5', '"odds": 1000000.0',
    '"odds": true', '"odds": null',
    '"model_prob": NaN', '"model_prob": -Infinity', '"model_prob": "0.6"', '"model_prob": 0',
    '"model_prob": 1', '"model_prob": 1.5', '"model_prob": -0.2',
])
async def test_process_signal_rejects_bad_numbers_with_no_bet_and_no_debit(monkeypatch, override):
    from sqlalchemy import select
    execution = _fake_redis(monkeypatch)
    await _wallets(system=1000.0)
    mid = await _match(hours_from_now=24)
    home, _ = await _team_names(mid)
    fields = {"match_id": mid, "selection": home, "odds": 2.0, "model_prob": 0.6}
    key = override.split(":")[0].strip('"')
    parts = [f'"{k}": {execution.json.dumps(v)}' for k, v in fields.items() if k != key]
    payload = "{" + ", ".join(parts + [override]) + "}"
    await execution.ExecutionService().process_signal(payload)
    async with AsyncSessionLocal() as s:
        assert (await s.execute(select(Bet))).scalars().all() == []
    assert await _balance("System") == 1000.0


async def test_process_signal_with_a_non_finite_stake_is_skipped(monkeypatch):
    import json
    from sqlalchemy import select
    execution = _fake_redis(monkeypatch)
    await _wallets(system=1000.0)
    mid = await _match(hours_from_now=24)
    home, _ = await _team_names(mid)
    svc = execution.ExecutionService()
    monkeypatch.setattr(svc, "calculate_kelly", lambda *a, **k: float("nan"))
    await svc.process_signal(json.dumps({"match_id": mid, "selection": home, "odds": 2.0, "model_prob": 0.6}))
    async with AsyncSessionLocal() as s:
        assert (await s.execute(select(Bet))).scalars().all() == []
    assert await _balance("System") == 1000.0


async def test_simultaneous_signals_cannot_overspend_the_wallet(monkeypatch):
    import asyncio
    import json
    from sqlalchemy import select
    execution = _fake_redis(monkeypatch)
    await _wallets(system=100.0)
    mid = await _match(hours_from_now=24)
    home, _ = await _team_names(mid)
    svc = execution.ExecutionService()
    monkeypatch.setattr(svc, "calculate_kelly", lambda *a, **k: 60.0)
    payload = json.dumps({"match_id": mid, "selection": home, "odds": 2.0, "model_prob": 0.6})
    await asyncio.gather(*[svc.process_signal(payload) for _ in range(4)])
    async with AsyncSessionLocal() as s:
        bets = (await s.execute(select(Bet))).scalars().all()
    assert len(bets) == 1
    assert await _balance("System") == 40.0


def test_cashout_value_is_deterministic_and_follows_the_documented_formula():
    import datetime as dt
    import math
    from backend.cashout import calculate_cashout_value as cash
    kick = dt.datetime(2026, 1, 1, 15, 0)
    mid = kick + dt.timedelta(minutes=45)
    assert len({cash(100, 3.0, "H", kick, now=mid) for _ in range(50)}) == 1
    assert cash(100, 3.0, "H", kick, now=kick - dt.timedelta(hours=1)) == pytest.approx(95.0)
    assert cash(100, 3.0, "H", kick, now=mid) == pytest.approx(100 * (1 - 0.25) * 0.95)
    assert cash(100, 4.0, "D", kick, now=mid) == pytest.approx((100 + 300 * math.sqrt(0.5)) * 0.95)
    assert cash(100, 3.0, "H", kick, now=kick + dt.timedelta(minutes=101)) == 0.0


def test_model_and_data_paths_do_not_depend_on_the_working_directory(tmp_path, monkeypatch):
    import inspect
    import os
    from backend import database, ml_model
    from backend.auto_betting.prediction_engine import PredictionEngine
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    monkeypatch.chdir(tmp_path)
    assert ml_model.MODEL_PATH == os.path.join(repo, "models", "model_xgb.json")
    default = inspect.signature(PredictionEngine.__init__).parameters["model_path"].default
    assert default == os.path.join(repo, "models", "model_xgb.json")
    if "SMART_BETS_DB" not in os.environ:
        assert os.path.isabs(database.DB_PATH)


def test_retrain_script_writes_next_to_the_repo_whatever_the_working_directory(tmp_path):
    import os
    import subprocess
    import sys
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = ("import runpy, os; m = runpy.run_path(os.path.join(%r, 'scripts', 'maintenance', 'auto_retrain.py'),"
            " run_name='not_main'); print(m['MODEL_DIR'])" % repo)
    env = dict(os.environ, SMART_BETS_DB=str(tmp_path / "x.db"))
    out = subprocess.run([sys.executable, "-c", code], cwd=tmp_path, env=env, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip().splitlines()[-1] == os.path.join(repo, "models")
    assert not (tmp_path / "logs").exists()


# ---- settlement pays once -------------------------------------------------------------------------------------

async def _winning_system_bet(stake=100.0, odds=2.0):
    mid = await _match(hours_from_now=-48, result="H")
    async with AsyncSessionLocal() as s:
        s.add(Bet(match_id=mid, bet_type="H", stake=stake, odds_taken=odds, status="PENDING", source="System"))
        await s.commit()
    return mid


async def test_concurrent_engine_settles_pay_a_bet_only_once():
    import asyncio
    from backend import betting_engine
    await _wallets(system=1000.0)
    await _winning_system_bet()
    results = await asyncio.gather(*[betting_engine.settle_bets() for _ in range(4)])
    assert sum(r["settled"] for r in results) == 1  # one settler wins the bet, the others find it taken
    assert await _balance("System") == 1200.0
    async with AsyncSessionLocal() as s:
        from sqlalchemy import select
        bet = (await s.execute(select(Bet))).scalars().one()
    assert bet.status == "WON" and bet.profit == 100.0


async def test_engine_settle_twice_in_a_row_pays_once():
    from backend import betting_engine
    await _wallets(system=1000.0)
    await _winning_system_bet()
    await betting_engine.settle_bets()
    await betting_engine.settle_bets()
    assert await _balance("System") == 1200.0


async def test_concurrent_v2_settles_pay_a_bet_only_once(monkeypatch):
    import asyncio
    import pandas as pd
    from backend.model_v2 import ledger
    monkeypatch.setattr(ledger, "load_matches", lambda: pd.DataFrame(
        columns=["date", "home", "away", "close_h", "close_d", "close_a"]))
    await _wallets(system=1000.0)
    await _winning_system_bet()
    results = await asyncio.gather(*[asyncio.to_thread(ledger.settle) for _ in range(4)])
    assert sum(r["settled"] for r in results) == 1
    assert await _balance("System") == 1200.0


async def _auto_bet(stake=50.0, odds=3.0):
    from backend.database import AutomatedBet
    mid = await _match(hours_from_now=-48, result="H")
    async with AsyncSessionLocal() as s:
        s.add(AutomatedBet(match_id=mid, selected_outcome="H", stake=stake, odds=odds, bankroll_before=1000.0))
        await s.commit()


async def test_concurrent_auto_settles_pay_a_bet_only_once():
    import asyncio
    await _wallets(user=1000.0)
    await _auto_bet()
    async with _client() as c:
        await asyncio.gather(*[c.post("/betting/settle-bets") for _ in range(4)])
    assert await _balance("User") == 1150.0  # 50 * 3.0 returned once


async def test_auto_settle_without_a_wallet_changes_nothing():
    from sqlalchemy import delete, select
    from backend.database import AutomatedBet, Wallet
    await _wallets(user=1000.0)
    await _auto_bet()
    async with AsyncSessionLocal() as s:
        await s.execute(delete(Wallet).where(Wallet.owner == "User"))
        await s.commit()
    async with _client() as c:
        r = await c.post("/betting/settle-bets")
    assert r.status_code == 404, r.text
    async with AsyncSessionLocal() as s:
        assert (await s.execute(select(AutomatedBet))).scalars().one().result is None


# ---- cash-out / cancel ----------------------------------------------------------------------------------------

async def _manual_bet(hours_from_now=24, stake=100.0):
    mid = await _match(hours_from_now=hours_from_now)
    async with AsyncSessionLocal() as s:
        b = Bet(match_id=mid, bet_type="H", stake=stake, odds_taken=2.0, status="PENDING", source="Manual")
        s.add(b)
        await s.commit()
        return b.id


async def _drop_wallet(owner):
    from sqlalchemy import delete
    from backend.database import Wallet
    async with AsyncSessionLocal() as s:
        await s.execute(delete(Wallet).where(Wallet.owner == owner))
        await s.commit()


async def _bet_status(bet_id):
    async with AsyncSessionLocal() as s:
        return (await s.get(Bet, bet_id)).status


@pytest.mark.parametrize("action", ["cashout", "cancel"])
async def test_cashout_and_cancel_without_a_wallet_return_an_error_and_change_nothing(action):
    await _wallets(user=1000.0)
    bet_id = await _manual_bet()
    await _drop_wallet("User")
    async with _client() as c:
        r = await c.post(f"/bets/{bet_id}/{action}")
    assert r.status_code == 404, r.text
    assert "wallet" in r.json()["detail"].lower()
    assert await _bet_status(bet_id) == "PENDING"


async def test_two_cashouts_of_one_bet_pay_once():
    import asyncio
    await _wallets(user=1000.0)
    bet_id = await _manual_bet()
    async with _client() as c:
        rs = await asyncio.gather(*[c.post(f"/bets/{bet_id}/cashout") for _ in range(3)])
    assert sorted(r.status_code for r in rs) == [200, 400, 400], [r.text for r in rs]
    paid = next(r for r in rs if r.status_code == 200).json()["cashout_value"]
    assert await _balance("User") == pytest.approx(1000.0 + paid)


async def test_cashout_races_with_cancel_pay_once():
    import asyncio
    await _wallets(user=1000.0)
    bet_id = await _manual_bet()
    async with _client() as c:
        rs = await asyncio.gather(c.post(f"/bets/{bet_id}/cashout"), c.post(f"/bets/{bet_id}/cancel"))
    assert sorted(r.status_code for r in rs) == [200, 400], [r.text for r in rs]
    bal = await _balance("User")
    assert float(bal) in (pytest.approx(1095.0), pytest.approx(1100.0))

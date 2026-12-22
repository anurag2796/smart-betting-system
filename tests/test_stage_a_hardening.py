"""Stage A verification tests: de-vigging, exact Kelly, risk kill-switch, Dixon-Coles, walk-forward, paper-only invariant."""
from __future__ import annotations

import asyncio
import math
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.betting_engine import calculate_kelly_stake
from backend.database import Base, RiskControl, Wallet
from backend.model_v2.data import load_local_soccerdata_index
from backend.model_v2.devig import clv_against_fair, devig_power, devig_proportional, devig_shin
from backend.services.execution import ExecutionService
from backend.services.kelly_solver import SimultaneousKellySolver
from backend.services.quant import check_model_artifact, dixon_coles_1x2, estimate_match_probs
from backend.validation.walk_forward import WalkForwardValidator, chronological_splits
from backend.wallet_ops import check_risk_limits, credit_wallet, debit_wallet


def test_devig_methods_sum_to_one_and_remove_overround():
    odds = [1.80, 3.60, 4.50]
    p_prop, ov = devig_proportional(odds)
    p_pow, ov2 = devig_power(odds)
    p_shin, ov3 = devig_shin(odds)
    assert ov > 1.0 and math.isclose(ov, ov2) and math.isclose(ov, ov3)
    for probs in (p_prop, p_pow, p_shin):
        assert math.isclose(float(probs.sum()), 1.0, abs_tol=1e-9)
        assert np.all((probs > 0.0) & (probs < 1.0))
    # Power & Shin penalize longshots more than proportional normalization
    assert p_pow[2] <= p_prop[2] + 1e-6


def test_devigged_clv_sign():
    closing = [2.00, 3.50, 4.00]
    assert clv_against_fair(2.40, closing, 0, method="power") > 0.0
    assert clv_against_fair(1.70, closing, 0, method="power") < 0.0


def test_exact_kelly_golden_values():
    # Fair odds 3.00, true prob 0.40 => edge = 0.40 - 1/3 = 0.066667
    # Exact full Kelly: (0.40*3.0 - 1)/(3.0 - 1) = 0.20/2 = 0.10
    # Quarter Kelly (0.25): 0.025 * 1000 = 25.00
    edge = 0.40 - (1.0 / 3.0)
    stake = calculate_kelly_stake(edge, 3.0, 1000.0, kelly_fraction=0.25)
    assert math.isclose(stake, 25.0, abs_tol=1e-6)
    exec_svc = object.__new__(ExecutionService)
    assert math.isclose(exec_svc.calculate_kelly(1000.0, 0.40, 3.0, fraction=0.25), 25.0, abs_tol=1e-6)
    # Walk-forward validator matches exact Kelly
    wf = WalkForwardValidator(initial_bankroll=1000.0, kelly_fraction=0.25)
    assert math.isclose(wf.calculate_kelly_stake(edge, 3.0), 25.0, abs_tol=1e-6)
    # Non-positive edge returns 0
    assert calculate_kelly_stake(0.0, 2.5, 1000.0) == 0.0


def test_dixon_coles_deterministic_and_fail_closed():
    p1 = dixon_coles_1x2(1.8, 1.1)
    p2 = dixon_coles_1x2(1.8, 1.1)
    assert p1 == p2
    assert math.isclose(sum(p1.values()), 1.0, abs_tol=1e-9)
    assert p1["H"] > p1["A"]
    assert estimate_match_probs({"id": 1}) is None
    ready, reason = check_model_artifact("/tmp/definitely_missing_model_artifact_xyz.json")
    assert not ready and "quarantined" in reason


def test_quant_has_no_random_uniform():
    src = Path("backend/services/quant.py").read_text(encoding="utf-8")
    assert "random.uniform" not in src


def test_chronological_splits_have_embargo():
    df = pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=40, freq="D"),
        "val": range(40),
    }).sample(frac=1.0, random_state=7)
    splits = list(chronological_splits(df, date_col="date", n_splits=3, embargo_days=2))
    assert len(splits) == 3
    for tr, te in splits:
        assert df.loc[tr, "date"].max() + pd.Timedelta(days=2) <= df.loc[te, "date"].min()


def test_covariance_kelly_penalizes_positive_correlation():
    bets = [
        {"id": "b1", "prob": 0.56, "odds": 2.0},
        {"id": "b2", "prob": 0.56, "odds": 2.0},
    ]
    # Unit binary return variance at p=0.56, odds=2.0 is ~0.9856 (interior optimum < max caps).
    solver = SimultaneousKellySolver(max_total_fraction=0.50, max_single_bet=0.25, kelly_fraction=0.5)
    ind = solver.solve_with_covariance(bets, np.diag([0.9856, 0.9856]))
    corr = solver.solve_with_covariance(bets, np.array([[0.9856, 0.7885], [0.7885, 0.9856]]))
    assert sum(corr.values()) < sum(ind.values())


def test_local_soccerdata_bridge_read_only(tmp_path):
    fm = tmp_path / "FotMob" / "leagues"
    fm.mkdir(parents=True)
    (fm / "epl.json").write_text("{}")
    idx = load_local_soccerdata_index(str(tmp_path))
    assert "FotMob" in idx and len(idx["FotMob"]) == 1


def test_risk_controls_and_atomic_numeric_wallet(tmp_path):
    async def _run():
        db = tmp_path / "risk.db"
        engine = create_async_engine(f"sqlite+aiosqlite:///{db}")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with maker() as s:
            s.add(Wallet(owner="System", balance=Decimal("1000.00")))
            await s.commit()
            assert await debit_wallet(s, "System", Decimal("100.00"))
            assert not await debit_wallet(s, "System", Decimal("2000.00"))
            assert await credit_wallet(s, "System", Decimal("50.00"))
            ok, msg = await check_risk_limits(s, Decimal("950.00"), daily_pnl=Decimal("0.00"))
            assert ok and msg == "ok"
            # Daily loss breach engages persistent kill-switch
            ok2, msg2 = await check_risk_limits(s, Decimal("950.00"), daily_pnl=Decimal("-300.00"))
            assert not ok2 and msg2 == "daily_loss_cap_breached"
            ok3, msg3 = await check_risk_limits(s, Decimal("950.00"), daily_pnl=Decimal("0.00"))
            assert not ok3 and msg3 == "kill_switch_engaged"
            await s.commit()
        await engine.dispose()

    asyncio.run(_run())


def test_paper_only_no_live_bookmaker_submission():
    # Ensure no live bet-placement endpoints or real-money credentials exist in active services.
    for p in Path("backend/services").glob("*.py"):
        txt = p.read_text(encoding="utf-8").lower()
        assert "place_real_order" not in txt
        assert "betfair_api_key" not in txt

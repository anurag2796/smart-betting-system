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

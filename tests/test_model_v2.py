import json
import os

import numpy as np
import pandas as pd
import pytest

from backend.model_v2 import features as F
from backend.model_v2 import train as T
from backend.model_v2.data import fair_probs


def _matches(n_rounds=30, seed=0):
    rng = np.random.default_rng(seed)
    teams = [f"T{i}" for i in range(6)]
    rows, day = [], pd.Timestamp("2018-08-01")
    for r in range(n_rounds):
        order = rng.permutation(teams)
        for h, a in zip(order[::2], order[1::2]):
            hg, ag = rng.poisson(1.5), rng.poisson(1.1)
            rows.append(dict(div="E0", season=2018 + r // 15, date=day, home=h, away=a, hg=hg, ag=ag,
                             hst=hg + 3, ast=ag + 2, avg_h=2.2, avg_d=3.3, avg_a=3.4,
                             book_h=2.2, book_d=3.3, book_a=3.4, max_h=2.3, max_d=3.4, max_a=3.6,
                             sharp_h=2.25, sharp_d=3.35, sharp_a=3.45, sharp_src="pinnacle",
                             close_h=2.2, close_d=3.3, close_a=3.5,
                             res=0 if hg > ag else 1 if hg == ag else 2))
        day += pd.Timedelta(days=7)
    return pd.DataFrame(rows)


def test_features_never_see_the_match_itself_or_later_ones():
    m = _matches()
    base, _ = F.build(m)
    k = 40
    changed = m.copy()
    changed.loc[k:, ["hg", "ag"]] = [[9, 0]] * (len(m) - k)  # rewrite this match and all later ones
    after, _ = F.build(changed)
    cols = [c for c in F.FEATURES if c != "div"]
    pd.testing.assert_frame_equal(base.loc[:k, cols], after.loc[:k, cols])
    assert not base.loc[k + 6:, cols].equals(after.loc[k + 6:, cols])


def test_fair_probs_remove_the_margin():
    ph, pd_, pa, over = fair_probs(2.0, 3.4, 3.8)
    assert ph + pd_ + pa == pytest.approx(1.0)
    assert over > 1.0
    assert ph > pa > 0


def test_dixon_coles_probabilities_sum_to_one_and_favour_the_stronger_side():
    h, d, a = F._dc_probs(2.0, 0.8)
    assert h + d + a == pytest.approx(1.0)
    assert h > a


def _pred():
    return pd.DataFrame({
        "div": ["E0"] * 3, "season": [2020] * 3, "date": pd.to_datetime(["2020-09-01"] * 3),
        "home": ["A", "C", "E"], "away": ["B", "D", "F"], "res": [0, 2, 1],
        "p_h": [0.60, 0.30, 0.40], "p_d": [0.20, 0.30, 0.30], "p_a": [0.20, 0.40, 0.30],
        "book_h": [2.0, 3.0, 2.4], "book_d": [3.5, 3.4, 3.2], "book_a": [4.0, 2.0, 3.0],
        "close_h": [1.9, 3.2, 2.5], "close_d": [3.6, 3.4, 3.2], "close_a": [4.2, 2.3, 3.0],
    })


def test_candidate_bets_pick_the_best_edge_and_settle_correctly():
    b = T.candidate_bets(_pred(), min_edge=0.05, max_price=6.0, strategy="model")
    # A: home 0.6*2.0-1=+0.20 (bet, wins); C: best is home 0.3*3.0-1=-0.10 (skip); E: none above 5%
    assert list(b.home) == ["A"]
    row = b.iloc[0]
    assert row.pick == 0 and row.won and row.profit == pytest.approx(1.0)
    q = fair_probs(1.9, 3.6, 4.2)[0]
    assert row.clv == pytest.approx(q * 2.0 - 1)


def test_price_cap_and_disabled_rule_place_no_bets():
    assert T.candidate_bets(_pred(), 0.05, 1.5, "model").empty
    assert T.candidate_bets(_pred(), None, None, "model", enabled=False).empty


def test_rule_is_switched_off_when_validation_has_no_closing_line_value():
    pred = _pred()
    pred = pd.concat([pred] * 200, ignore_index=True)
    pred["season"] = 2012
    pred[["close_h", "close_d", "close_a"]] = [[2.6, 3.2, 2.9]] * len(pred)  # the price drifted out: the market moved against every pick
    pred[["p_h", "p_d", "p_a"]] = [[0.6, 0.2, 0.2]] * len(pred)
    pred[["book_h", "book_d", "book_a"]] = [[2.0, 3.5, 4.0]] * len(pred)
    rule, _ = T.choose_rule(pred, "model")
    assert rule["enabled"] is False


def test_fixture_predictions_skip_games_already_played(tmp_path, monkeypatch):
    m = _matches()
    feats, state = F.build(m)
    model = T.fit(feats)
    future = pd.Timestamp.today().normalize() + pd.Timedelta(days=2)
    fx = m.tail(2).copy()
    fx.loc[fx.index[1], "date"] = future
    fx["time"] = "15:00"
    monkeypatch.setattr(T, "load_fixtures", lambda: fx.reset_index(drop=True))
    rules = {"model": {"min_edge": 0.0, "max_price": 6.0, "enabled": True},
             "sharp": {"min_edge": None, "max_price": None, "enabled": False}}
    out = T.predict_fixtures(model, state, rules, played=m)
    assert len(out) == 1 and out[0]["date"] == future.strftime("%Y-%m-%d")
    p = out[0]["prob"]
    assert p["home"] + p["draw"] + p["away"] == pytest.approx(1.0, abs=1e-3)
    assert out[0]["sharp_value"] is None


def test_live_rows_use_model_predictions(tmp_path, monkeypatch):
    from backend.model_v2 import routes
    fx = {"league": "Premier League", "div": "E0", "date": "2026-12-12", "time": "15:00",
          "home": "Arsenal", "away": "Everton",
          "prob": {"home": 0.6, "draw": 0.25, "away": 0.15}, "odds": {"home": 1.8, "draw": 3.8, "away": 5.0},
          "model_value": None,
          "sharp_value": {"pick": "home", "price": 1.9, "prob": 0.58, "ev": 0.102, "bet": True, "stake": 20.0}}
    monkeypatch.setattr(routes, "OUT_DIR", str(tmp_path))
    assert routes.live_rows() == []
    (tmp_path / "predictions.json").write_text(json.dumps({"fixtures": [fx]}))
    row = routes.live_rows()[0]
    assert row["ai_prob"] == "0.60 | 0.25 | 0.15"
    assert row["recommendation"].startswith("VIRTUAL BET Arsenal")


def test_paper_trading_places_once_then_settles_with_clv(tmp_path, monkeypatch):
    from sqlalchemy import select

    from backend.database import Bet, Match, SyncSessionLocal, Team, Wallet
    from backend.model_v2 import ledger as L

    with SyncSessionLocal() as s:
        h, a = Team(name="Ledger Home"), Team(name="Ledger Away")
        s.add_all([h, a])
        s.flush()
        m = Match(date=pd.Timestamp("2030-05-04").to_pydatetime(), home_team_id=h.id, away_team_id=a.id, league_id=39)
        s.add(m)
        s.commit()
        match_id = m.id
    fx = {"date": "2030-05-04", "home": "Ledger Home", "away": "Ledger Away", "model_value": None,
          "sharp_value": {"pick": "home", "price": 2.5, "prob": 0.45, "ev": 0.125, "bet": True, "stake": 20.0}}
    (tmp_path / "predictions.json").write_text(json.dumps({"fixtures": [fx]}))
    monkeypatch.setattr(L, "OUT_DIR", str(tmp_path))

    def user_balance():
        with SyncSessionLocal() as s:
            w = s.execute(select(Wallet).where(Wallet.owner == "User")).scalars().first()
            return w.balance if w else None

    before = user_balance()
    assert L.place() == {"placed": 1}
    assert L.place() == {"placed": 0}  # never twice on the same match
    with SyncSessionLocal() as s:
        assert s.execute(select(Wallet).where(Wallet.owner == "System")).scalar_one().balance == pytest.approx(980.0)
        m = s.get(Match, match_id)
        m.home_score, m.away_score, m.full_time_result = 2, 1, "H"
        s.commit()

    played = pd.DataFrame([dict(date=pd.Timestamp("2030-05-04"), home="Ledger Home", away="Ledger Away",
                                close_h=2.2, close_d=3.4, close_a=3.3)])
    monkeypatch.setattr(L, "load_matches", lambda: played)
    assert L.settle() == {"settled": 1}
    with SyncSessionLocal() as s:
        b = s.execute(select(Bet).where(Bet.match_id == match_id)).scalar_one()
        assert b.status == "WON" and b.profit == pytest.approx(30.0)
        assert b.clv == pytest.approx(fair_probs(2.2, 3.4, 3.3)[0] * 2.5 - 1)
        assert s.execute(select(Wallet).where(Wallet.owner == "System")).scalar_one().balance == pytest.approx(1030.0)
    assert user_balance() == before  # the person's own wallet is never used


def test_writes_from_other_sites_are_refused(monkeypatch):
    from fastapi.testclient import TestClient

    from backend.main import app
    from backend.model_v2 import routes
    monkeypatch.setattr(routes, "_run_refresh", lambda all_seasons: None)  # don't download anything
    c = TestClient(app)
    evil = c.post("/api/v2/refresh", headers={"Origin": "https://evil.example"})
    assert evil.status_code == 403
    assert c.post("/bets/manual", headers={"Origin": "https://evil.example"}, json={}).status_code == 403
    ok = c.post("/api/v2/refresh", headers={"Origin": "http://127.0.0.1:5173"})
    assert ok.status_code == 200
    routes._refresh["running"] = False
    assert c.get("/api/v2/wallet", headers={"Origin": "https://evil.example"}).headers.get("access-control-allow-origin") is None

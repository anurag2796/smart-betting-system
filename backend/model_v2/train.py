"""Walk-forward training, an honest backtest, and today's predictions.

Usage:  python -m backend.model_v2.train

Protocol
1. Features come from features.build (no look-ahead).
2. For every season S from FIRST_TEST on, a model is trained on seasons
   before S only and used to predict S.
3. The betting rule (minimum edge, maximum price) is picked on the
   validation seasons only, then applied unchanged to the later test seasons.
   Test results are therefore out-of-sample for both the model and the rule.
4. Bets are priced at one real bookmaker (Bet365), not the best price across
   books, and judged against Pinnacle's closing line (CLV) as well as results.
"""
from __future__ import annotations

import copy
import json
import os
import time

import numpy as np
import pandas as pd
import xgboost as xgb

from .data import LEAGUES, ROOT, fair_probs, load_fixtures, load_matches
from .features import FEATURES, build, describe, feature_matrix

OUT_DIR = os.path.join(ROOT, "data", "model_v2")
FIRST_TRAIN = 2006          # 2005/06 only warms the ratings up
FIRST_TEST = 2010
VALIDATION = range(2010, 2019)  # rule selection
TEST_FROM = 2019                # untouched until the rule is fixed
KELLY_FRACTION = 0.25
MAX_STAKE = 0.02
START_BANK = 1000.0

PARAMS = dict(
    objective="multi:softprob", num_class=3, eval_metric="mlogloss",
    max_depth=2, eta=0.02, subsample=0.8, colsample_bytree=0.8,
    min_child_weight=50, reg_lambda=5.0, nthread=8, verbosity=0,
)
ROUNDS = 300
MARKET = ["mkt_h", "mkt_d", "mkt_a"]
MODEL_FEATURES = [f for f in FEATURES if f not in MARKET]
PRIOR = np.array([[0.45, 0.27, 0.28]])  # used only when a match has no prices


def _margin(df: pd.DataFrame) -> np.ndarray:
    """The market's own view, in log space: the model learns corrections to it."""
    mk = df[MARKET].to_numpy(dtype=float)
    mk = np.where(np.isnan(mk), PRIOR, mk)
    return np.log(np.clip(mk, 1e-6, 1)).ravel()


def _dmatrix(df: pd.DataFrame, label: bool) -> xgb.DMatrix:
    x = feature_matrix(df)[MODEL_FEATURES]
    return xgb.DMatrix(x, label=df.res.values if label else None,
                       base_margin=_margin(df), feature_names=MODEL_FEATURES)


def fit(df: pd.DataFrame) -> xgb.Booster:
    return xgb.train(PARAMS, _dmatrix(df, True), ROUNDS)


def predict(model: xgb.Booster, df: pd.DataFrame) -> np.ndarray:
    return model.predict(_dmatrix(df, False))


def log_loss(p: np.ndarray, y: np.ndarray) -> float:
    return float(-np.mean(np.log(np.clip(p[np.arange(len(y)), y], 1e-12, 1))))


def brier(p: np.ndarray, y: np.ndarray) -> float:
    onehot = np.eye(3)[y]
    return float(np.mean(np.sum((p - onehot) ** 2, axis=1)))


def walk_forward(feats: pd.DataFrame) -> pd.DataFrame:
    parts = []
    for season in sorted(feats.season.unique()):
        if season < FIRST_TEST:
            continue
        train = feats[(feats.season >= FIRST_TRAIN) & (feats.season < season)]
        test = feats[feats.season == season].copy()
        t0 = time.time()
        p = predict(fit(train), test)
        test[["p_h", "p_d", "p_a"]] = p
        parts.append(test)
        print(f"  season {season}/{(season + 1) % 100:02d}: trained on {len(train):,}, "
              f"predicted {len(test):,} ({time.time() - t0:.1f}s)")
    return pd.concat(parts)


STRATEGIES = {
    # name: (probability columns, price columns, description)
    "model": (["p_h", "p_d", "p_a"], ["book_h", "book_d", "book_a"],
              "Market-anchored model, priced at one bookmaker (Bet365)"),
    "sharp": (["q_h", "q_d", "q_a"], ["max_h", "max_d", "max_a"],
              "Sharp fair price (Pinnacle, else Betfair exchange) vs the best bookmaker price"),
}


def add_sharp_probs(df: pd.DataFrame) -> pd.DataFrame:
    qh, qd, qa, _ = fair_probs(df.sharp_h, df.sharp_d, df.sharp_a)
    df["q_h"], df["q_d"], df["q_a"] = qh, qd, qa
    return df


def candidate_bets(pred: pd.DataFrame, min_edge, max_price, strategy: str = "model", enabled: bool = True) -> pd.DataFrame:
    if not enabled or min_edge is None:
        return pred.iloc[0:0].assign(clv=pd.Series(dtype=float))
    prob_cols, price_cols, _ = STRATEGIES[strategy]
    p = pred[prob_cols].to_numpy(dtype=float)
    price = pred[price_cols].to_numpy(dtype=float)
    ev = p * price - 1
    ev = np.where((price > 1.01) & (price <= max_price) & ~np.isnan(ev), ev, -np.inf)
    pick = np.argmax(ev, axis=1)
    best = ev[np.arange(len(ev)), pick]
    keep = best > min_edge
    b = pred.loc[keep, ["div", "season", "date", "home", "away", "res"]].copy()
    rows = np.where(keep)[0]
    b["pick"] = pick[keep]
    b["price"] = price[rows, pick[keep]]
    b["prob"] = p[rows, pick[keep]]
    b["ev"] = best[keep]
    b["won"] = (b.res.values == b.pick.values)
    b["profit"] = np.where(b.won, b.price - 1, -1.0)
    close = pred[["close_h", "close_d", "close_a"]].to_numpy(dtype=float)[rows]
    qh, qd, qa, _ = fair_probs(close[:, 0], close[:, 1], close[:, 2])
    q = np.stack([qh, qd, qa], axis=1)[np.arange(len(rows)), pick[keep]]
    b["clv"] = q * b.price.values - 1  # expected value at the closing fair price
    return b


def summarize(b: pd.DataFrame) -> dict:
    if b.empty:
        return {"bets": 0}
    clv = b.clv.dropna()
    return {
        "bets": int(len(b)),
        "win_rate": round(float(b.won.mean()), 4),
        "avg_price": round(float(b.price.mean()), 3),
        "roi": round(float(b.profit.mean()), 4),
        "roi_ci95": [round(float(x), 4) for x in _bootstrap_ci(b.profit.values)],
        "avg_clv": round(float(clv.mean()), 4) if len(clv) else None,
        "beat_close_rate": round(float((clv > 0).mean()), 4) if len(clv) else None,
    }


def _bootstrap_ci(x: np.ndarray, n: int = 2000, seed: int = 7) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    means = rng.choice(x, size=(n, len(x)), replace=True).mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def kelly_sim(b: pd.DataFrame) -> dict:
    bank, peak, max_dd, curve = START_BANK, START_BANK, 0.0, []
    for day, g in b.sort_values("date").groupby("date"):
        start = bank
        f = np.minimum(MAX_STAKE, KELLY_FRACTION * g.ev.to_numpy() / (g.price.to_numpy() - 1))
        f = f / max(1.0, f.sum())  # a day's stakes can never add up to more than the bank
        bank += start * float(np.sum(f * g.profit.to_numpy()))
        peak = max(peak, bank)
        max_dd = max(max_dd, 1 - bank / peak)
        curve.append((str(day.date()), round(bank, 2)))
    step = max(1, len(curve) // 200)
    return {"start": START_BANK, "end": round(bank, 2), "max_drawdown": round(max_dd, 4),
            "curve": curve[::step] + curve[-1:]}


def choose_rule(pred: pd.DataFrame, strategy: str) -> tuple[dict, list]:
    """Pick the rule on validation seasons only.

    Results are too noisy to choose by (a few hundred bets at odds near 4 give
    a +/-20% range on return), so the rule is chosen by total value against the
    closing line: average CLV times number of bets. If no rule has positive
    closing-line value the strategy is switched off.
    """
    val = pred[pred.season.isin(VALIDATION)]
    grid = []
    for min_edge in (0.0, 0.01, 0.02, 0.03, 0.05, 0.08):
        for max_price in (2.5, 4.0, 6.0):
            b = candidate_bets(val, min_edge, max_price, strategy)
            g = {"min_edge": min_edge, "max_price": max_price, **summarize(b)}
            g["clv_total"] = round(float(b.clv.dropna().sum()), 2) if len(b) else 0.0
            grid.append(g)
    ok = [g for g in grid if g["bets"] >= 400 and (g.get("avg_clv") or 0) > 0]
    if not ok:
        return {"min_edge": None, "max_price": None, "enabled": False}, grid
    best = max(ok, key=lambda g: g["clv_total"])
    return {"min_edge": best["min_edge"], "max_price": best["max_price"], "enabled": True}, grid


def calibration(pred: pd.DataFrame) -> list:
    p = pred[["p_h", "p_d", "p_a"]].values.ravel()
    y = np.eye(3)[pred.res.values].ravel()
    bins = np.linspace(0, 1, 11)
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum() >= 50:
            out.append({"bin": f"{lo:.1f}-{hi:.1f}", "n": int(m.sum()),
                        "predicted": round(float(p[m].mean()), 4), "actual": round(float(y[m].mean()), 4)})
    return out


def accuracy_report(pred: pd.DataFrame) -> dict:
    has_mkt = pred[["mkt_h", "mkt_d", "mkt_a"]].notna().all(axis=1)
    sub = pred[has_mkt]
    y = sub.res.values
    model_p = sub[["p_h", "p_d", "p_a"]].values
    mkt_p = sub[["mkt_h", "mkt_d", "mkt_a"]].values
    dc_p = sub[["dc_h", "dc_d", "dc_a"]].values
    return {
        "matches": int(len(sub)),
        "log_loss": {"model": round(log_loss(model_p, y), 5), "market": round(log_loss(mkt_p, y), 5),
                     "dixon_coles_only": round(log_loss(dc_p, y), 5)},
        "brier": {"model": round(brier(model_p, y), 5), "market": round(brier(mkt_p, y), 5)},
        "accuracy": {"model": round(float((model_p.argmax(1) == y).mean()), 4),
                     "market": round(float((mkt_p.argmax(1) == y).mean()), 4)},
    }


def _stake(ev: float, price: float) -> float:
    return min(MAX_STAKE, KELLY_FRACTION * ev / (price - 1))


def _best(probs, prices, rule):
    if not rule.get("enabled", True):
        return None
    ev = [probs[k] * prices[k] - 1 if prices[k] == prices[k] and prices[k] > 1.01 and probs[k] == probs[k] else None
          for k in range(3)]
    valid = [k for k in range(3) if ev[k] is not None and prices[k] <= rule["max_price"]]
    if not valid:
        return None
    k = max(valid, key=lambda j: ev[j])
    bet = ev[k] > rule["min_edge"]
    return {"pick": ["home", "draw", "away"][k], "price": float(prices[k]), "prob": round(float(probs[k]), 4),
            "ev": round(float(ev[k]), 4), "bet": bool(bet),
            "stake": round(_stake(ev[k], prices[k]) * START_BANK, 2) if bet else 0.0}


def predict_fixtures(model, state, rules, played: pd.DataFrame | None = None) -> list:
    """Predict fixtures that have not been played yet.

    football-data.co.uk refreshes fixtures.csv a few times a week (weekend games
    usually appear on Thursday or Friday), so the file can still list games whose
    results are already in. Those are dropped here.
    """
    fx = load_fixtures()
    if fx.empty:
        return []
    if played is not None:
        done = set(zip(played.date, played.home, played.away))
        fx = fx[[k not in done for k in zip(fx.date, fx.home, fx.away)]]
    fx = fx[fx.date >= pd.Timestamp.today().normalize()]
    if fx.empty:
        return []
    st = copy.deepcopy(state)
    rows = [describe(st, r.div, r.season, r.date, r.home, r.away, (r.avg_h, r.avg_d, r.avg_a)) for r in fx.itertuples()]
    feats = pd.concat([fx.reset_index(drop=True), pd.DataFrame(rows).rename(columns={"div": "div_i"})], axis=1)
    feats = add_sharp_probs(feats)
    p = predict(model, feats)
    r2 = lambda x: None if x != x else round(float(x), 4)
    out = []
    for i, r in feats.iterrows():
        q = [r.q_h, r.q_d, r.q_a]
        out.append({
            "league": LEAGUES[r["div"]][0], "div": r["div"],
            "date": r.date.strftime("%Y-%m-%d"), "time": r.time,
            "home": r.home, "away": r.away,
            "prob": {"home": r2(p[i][0]), "draw": r2(p[i][1]), "away": r2(p[i][2])},
            "market": {"home": r2(r.mkt_h), "draw": r2(r.mkt_d), "away": r2(r.mkt_a)},
            "sharp": {"home": r2(q[0]), "draw": r2(q[1]), "away": r2(q[2]), "source": r.sharp_src},
            "odds": {"home": r2(r.book_h), "draw": r2(r.book_d), "away": r2(r.book_a)},
            "best_odds": {"home": r2(r.max_h), "draw": r2(r.max_d), "away": r2(r.max_a)},
            "expected_goals": {"home": round(float(r.lam_h), 2), "away": round(float(r.lam_a), 2)},
            "model_value": _best(p[i], [r.book_h, r.book_d, r.book_a], rules["model"]),
            "sharp_value": _best(q, [r.max_h, r.max_d, r.max_a], rules["sharp"]),
        })
    return out


def strategy_report(pred: pd.DataFrame, strategy: str, rule: dict, grid: list) -> dict:
    test = pred[pred.season >= TEST_FROM]
    val = pred[pred.season.isin(VALIDATION)]
    bets_test = candidate_bets(test, strategy=strategy, **rule)
    by_src = {}
    if strategy == "sharp":
        src = test.loc[bets_test.index, "sharp_src"]
        by_src = {str(k): summarize(g) for k, g in bets_test.groupby(src.values)}
    return {
        "description": STRATEGIES[strategy][2], "rule": rule,
        "validation": summarize(candidate_bets(val, strategy=strategy, **rule)),
        "test": summarize(bets_test),
        "test_kelly": kelly_sim(bets_test),
        "test_by_league": {LEAGUES[d][0]: summarize(g) for d, g in bets_test.groupby("div")},
        "test_by_season": {f"{s}/{(s + 1) % 100:02d}": summarize(g) for s, g in bets_test.groupby("season")},
        "test_by_reference": by_src,
        "rule_grid_validation": grid,
    }


def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    t0 = time.time()
    matches = load_matches()
    print(f"Loaded {len(matches):,} matches, {matches.season.min()}-{matches.season.max() + 1}, "
          f"{matches['div'].nunique()} leagues")
    feats, state = build(matches)
    print(f"Built features in {time.time() - t0:.1f}s")

    pred = add_sharp_probs(walk_forward(feats))
    rules, strategies = {}, {}
    for name in STRATEGIES:
        rules[name], grid = choose_rule(pred, name)
        strategies[name] = strategy_report(pred, name, rules[name], grid)

    test = pred[pred.season >= TEST_FROM]
    val = pred[pred.season.isin(VALIDATION)]
    final = fit(feats[feats.season >= FIRST_TRAIN])
    final.save_model(os.path.join(OUT_DIR, "model.json"))
    fixtures = predict_fixtures(final, state, rules, matches)

    report = {
        "generated": time.strftime("%Y-%m-%d %H:%M"),
        "data": {"matches": int(len(matches)), "leagues": [LEAGUES[d][0] for d in LEAGUES],
                 "first_season": int(matches.season.min()), "last_match": str(matches.date.max().date()),
                 "source": "football-data.co.uk"},
        "protocol": {"train_from": FIRST_TRAIN, "validation": f"{VALIDATION.start}-{VALIDATION.stop - 1}",
                     "test_from": TEST_FROM, "closing_line": "Pinnacle, else Betfair exchange, else market average",
                     "kelly_fraction": KELLY_FRACTION, "max_stake": MAX_STAKE, "virtual_bankroll": START_BANK},
        "accuracy": {"validation": accuracy_report(val), "test": accuracy_report(test)},
        "calibration_test": calibration(test),
        "strategies": strategies,
        "feature_importance": {k: round(v, 2) for k, v in sorted(final.get_score(importance_type="gain").items(),
                                                                  key=lambda kv: -kv[1])},
    }
    with open(os.path.join(OUT_DIR, "report.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    with open(os.path.join(OUT_DIR, "predictions.json"), "w") as f:
        json.dump({"generated": report["generated"], "rules": rules, "fixtures": fixtures}, f, indent=1, default=str)

    acc = report["accuracy"]["test"]
    print(f"\nTest {TEST_FROM}+ ({acc['matches']:,} matches) log loss: model {acc['log_loss']['model']} "
          f"vs market {acc['log_loss']['market']} vs Dixon-Coles {acc['log_loss']['dixon_coles_only']}")
    for name, s in strategies.items():
        k = s["test_kelly"]
        print(f"[{name}] rule {s['rule']}\n  validation {s['validation']}\n  test       {s['test']}\n"
              f"  Kelly {k['start']} -> {k['end']} (max drawdown {k['max_drawdown']:.1%})")
        if s["test_by_reference"]:
            print(f"  by reference: {s['test_by_reference']}")
    flagged = {n: sum(1 for f in fixtures if f[f'{n}_value'] and f[f'{n}_value']['bet']) for n in STRATEGIES}
    print(f"Upcoming fixtures: {len(fixtures)}, flagged {flagged}")
    print(f"Done in {time.time() - t0:.0f}s -> {OUT_DIR}")


if __name__ == "__main__":
    main()

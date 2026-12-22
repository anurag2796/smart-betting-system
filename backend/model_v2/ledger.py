"""Keep the dashboard's database in step with the data and run the paper-trading loop.

1. sync_matches: every played match and upcoming fixture goes into SQLite
   (teams, matches with scores, Bet365 prices).
2. settle: pending virtual bets are settled against results, with closing-line
   value recorded from the closing prices.
3. place: flagged fixtures get a virtual bet sized by quarter Kelly on the
   current virtual balance. Nothing here touches real money or a bookmaker.
"""
from __future__ import annotations

import datetime as dt
import json
import os

import numpy as np
import pandas as pd
from sqlalchemy import null, select, update

from ..database import (Base, Bet, DailyStats, FeatureImportance, Match, ModelVersion, Odds, SyncSessionLocal,
                        Team, Wallet, sync_engine)
from .data import LEAGUES, fair_probs, load_fixtures, load_matches
from .train import OUT_DIR, PARAMS, ROUNDS, START_BANK

SIDE = {"home": "H", "draw": "D", "away": "A"}
BOOKMAKER = "Bet365 (football-data.co.uk)"
RESCHEDULE_DAYS = 120  # a home/away pairing meets once a season in a league


def _season(d: dt.datetime) -> int:
    return d.year if d.month >= 7 else d.year - 1


def _same_game_rows(s, m: Match):
    """Match rows for the same league game (same home and away team, same season, close in time)."""
    lo, hi = m.date - dt.timedelta(days=RESCHEDULE_DAYS), m.date + dt.timedelta(days=RESCHEDULE_DAYS)
    rows = s.execute(select(Match).where(Match.home_team_id == m.home_team_id, Match.away_team_id == m.away_team_id,
                                         Match.date >= lo, Match.date <= hi)).scalars().all()
    return [r for r in rows if _season(r.date) == _season(m.date)]


def _team_ids(session, names) -> dict:
    have = {t.name: t.id for t in session.execute(select(Team)).scalars()}
    for name in sorted(set(names) - set(have)):
        t = Team(name=name)
        session.add(t)
        session.flush()
        have[name] = t.id
    return have


def sync_matches(matches: pd.DataFrame | None = None, fixtures: pd.DataFrame | None = None) -> dict:
    Base.metadata.create_all(sync_engine)
    matches = load_matches() if matches is None else matches
    fixtures = load_fixtures() if fixtures is None else fixtures
    added = updated = 0
    with SyncSessionLocal() as s:
        teams = _team_ids(s, list(matches.home) + list(matches.away) + list(fixtures.get("home", [])) + list(fixtures.get("away", [])))
        existing = {(m.date, m.home_team_id, m.away_team_id): m for m in s.execute(select(Match)).scalars()}
        rows = [(r, True) for r in matches.itertuples()] + [(r, False) for r in fixtures.itertuples()]
        for r, played in rows:
            key = (r.date.to_pydatetime(), teams[r.home], teams[r.away])
            m = existing.get(key)
            if m is None:
                m = Match(date=key[0], home_team_id=key[1], away_team_id=key[2], league_id=LEAGUES[r.div][1])
                s.add(m)
                s.flush()
                existing[key] = m
                if r.book_h == r.book_h:
                    s.add(Odds(match_id=m.id, bookmaker=BOOKMAKER, home_win=float(r.book_h),
                               draw=float(r.book_d), away_win=float(r.book_a)))
                added += 1
            if played and m.full_time_result is None:
                m.home_score, m.away_score = int(r.hg), int(r.ag)
                m.full_time_result = "HDA"[int(r.res)]
                updated += 1
        s.commit()
    return {"matches_added": added, "results_filled": updated}


def _wallet(s) -> Wallet:
    w = s.execute(select(Wallet).where(Wallet.owner == "System")).scalars().first()
    if w is None:
        w = Wallet(owner="System", balance=START_BANK)
        s.add(w)
        s.flush()
    return w


def _played_instead(s, fixture: Match) -> Match | None:
    """The played game for a fixture that was moved to another date (postponed or rescheduled).

    Results arrive under the date the game was really played, which creates a second Match row,
    so a bet on the original fixture would otherwise stay pending for ever.
    """
    played = [r for r in _same_game_rows(s, fixture) if r.full_time_result is not None]
    return min(played, key=lambda r: abs(r.date - fixture.date), default=None)


def settle() -> dict:
    """Settle pending virtual bets whose match has a result.

    Each bet is claimed with a conditional update (PENDING -> WON/LOST), so two settlers running at once
    cannot both pay it: only the one that wins the claim adds the return to the wallet.
    """
    matches = load_matches()
    close = {(r.date.to_pydatetime(), r.home, r.away): (r.close_h, r.close_d, r.close_a) for r in matches.itertuples()}
    n = 0
    with SyncSessionLocal() as s:
        w = _wallet(s)
        wallet_id = w.id
        s.commit()
        payout = 0.0
        pending = s.execute(select(Bet).where(Bet.status == "PENDING", Bet.source == "System")).scalars().all()
        for b in pending:
            m = b.match
            new_match_id = b.match_id
            if m is not None and m.full_time_result is None:
                m = _played_instead(s, m)
                if m is not None:
                    new_match_id = m.id  # the fixture was rescheduled; settle against the game as played
            if m is None or m.full_time_result is None:
                continue
            won = m.full_time_result == b.bet_type
            values = {"status": "WON" if won else "LOST", "match_id": new_match_id,
                      "profit": b.stake * (b.odds_taken - 1) if won else -b.stake,
                      "settled_at": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)}
            c = close.get((m.date, m.home_team.name, m.away_team.name))
            if c and all(x == x for x in c):
                q = fair_probs(*c)["HDA".index(b.bet_type)]
                values["closing_odds"] = float(c["HDA".index(b.bet_type)])
                values["clv"] = float(q * b.odds_taken - 1)
            claimed = s.execute(update(Bet).where(Bet.id == b.id, Bet.status == "PENDING").values(**values))
            if claimed.rowcount != 1:
                continue  # another settler already took this bet
            if won:
                payout += b.stake * b.odds_taken  # stake was taken when the bet was placed
            n += 1
        if payout:
            from decimal import Decimal, ROUND_HALF_UP
            payout_dec = Decimal(str(payout)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            s.execute(update(Wallet).where(Wallet.id == wallet_id).values(balance=Wallet.balance + payout_dec))
        s.commit()
        _daily_stats(s)
    return {"settled": n}


def place() -> dict:
    """Place virtual bets on flagged fixtures (once per fixture)."""
    path = os.path.join(OUT_DIR, "predictions.json")
    if not os.path.exists(path):
        return {"placed": 0}
    with open(path) as f:
        fixtures = json.load(f)["fixtures"]
    placed = 0
    with SyncSessionLocal() as s:
        w = _wallet(s)
        teams = {t.name: t.id for t in s.execute(select(Team)).scalars()}
        for fx in fixtures:
            pick = next((fx[k] for k in ("sharp_value", "model_value") if fx.get(k) and fx[k]["bet"]), None)
            if pick is None or fx["home"] not in teams or fx["away"] not in teams:
                continue
            m = s.execute(select(Match).where(Match.date == dt.datetime.fromisoformat(fx["date"]),
                                              Match.home_team_id == teams[fx["home"]],
                                              Match.away_team_id == teams[fx["away"]])).scalars().first()
            if m is None or m.full_time_result is not None:
                continue
            # Once per game, also when the game was moved to a new date (that gives it a new Match row).
            same = [r.id for r in _same_game_rows(s, m)]
            if s.execute(select(Bet).where(Bet.match_id.in_(same), Bet.source == "System")).scalars().first():
                continue
            stake = round(float(w.balance) * pick["stake"] / START_BANK, 2)
            if stake < 1:
                continue
            from decimal import Decimal, ROUND_HALF_UP
            stake_dec = Decimal(str(stake)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            s.add(Bet(match_id=m.id, bet_type=SIDE[pick["pick"]], stake=stake,
                      odds_taken=pick["price"], status="PENDING", source="System",
                      clv=null()))  # unknown until the closing line is in (None would get the column's 0.0 default)
            w.balance = Decimal(str(w.balance)) - stake_dec
            placed += 1
        s.commit()
    return {"placed": placed}


def _daily_stats(s) -> None:
    # Cancelled bets were refunded: no stake was at risk, so they count neither as bets nor in staked.
    bets = [b for b in s.execute(select(Bet).where(Bet.source == "System",
                                                   Bet.status.in_(("WON", "LOST", "CASHOUT")))).scalars()]
    s.query(DailyStats).delete()
    staked = profit = 0.0
    by_day: dict = {}
    for b in sorted(bets, key=lambda b: b.settled_at or b.placed_at):
        day = (b.match.date if b.match else b.settled_at).replace(hour=0, minute=0, second=0, microsecond=0)
        by_day.setdefault(day, []).append(b)
    for day in sorted(by_day):
        g = by_day[day]
        staked += sum(b.stake for b in g)
        profit += sum(b.profit for b in g)
        s.add(DailyStats(date=day, total_bets=len(g), daily_profit=round(sum(b.profit for b in g), 2),
                         bankroll=round(START_BANK + profit, 2), roi=round(100 * profit / staked, 2) if staked else 0.0))
    s.commit()


def record_model() -> dict:
    """Store the trained model's summary so the Analytics tab shows it (once per training run)."""
    path = os.path.join(OUT_DIR, "report.json")
    if not os.path.exists(path):
        return {"model_recorded": False}
    with open(path) as f:
        rep = json.load(f)
    built = dt.datetime.strptime(rep["generated"], "%Y-%m-%d %H:%M")
    with SyncSessionLocal() as s:
        if s.execute(select(ModelVersion).where(ModelVersion.created_at == built)).scalars().first():
            return {"model_recorded": False}
        mv = ModelVersion(created_at=built, model_type="model_v2_market_xgb",
                          hyperparameters=json.dumps({**PARAMS, "rounds": ROUNDS}),
                          training_dataset_size=rep["data"]["matches"],
                          validation_log_loss=rep["accuracy"]["validation"]["log_loss"]["model"])
        s.add(mv)
        s.flush()
        s.add_all([FeatureImportance(model_version_id=mv.id, feature_name=k, importance_score=float(v))
                   for k, v in rep["feature_importance"].items()])
        s.commit()
    return {"model_recorded": True}


def run() -> dict:
    Base.metadata.create_all(sync_engine)
    out = record_model()
    out.update(sync_matches())
    out.update(settle())
    out.update(place())
    return out


if __name__ == "__main__":
    print(run())

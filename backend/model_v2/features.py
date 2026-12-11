"""Pre-match features built strictly from earlier matches.

Each match is described using only what was known before kick-off, then the
team ratings are updated with its result. Walking the table in date order
this way rules out look-ahead leakage by construction.

Ratings kept per team:
- Elo with home advantage and a goal-margin multiplier.
- A dynamic Poisson attack/defence rating (online maximum-likelihood steps),
  turned into Dixon-Coles match-outcome probabilities.
- Exponentially weighted goals and shots on target, for and against.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .data import DIV_INDEX, TIER, fair_probs

ELO_K = 20.0
ELO_HOME = 60.0
ELO_TIER_SHIFT = 120.0
POIS_LR = 0.035
POIS_TIER_SHIFT = 0.18
EW = 0.12
DC_RHO = -0.08
MAX_GOALS = 10

FEATURES = [
    "elo_diff", "elo_p_home",
    "lam_h", "lam_a", "dc_h", "dc_d", "dc_a",
    "gf_h", "ga_h", "gf_a", "ga_a",
    "sotf_h", "sota_h", "sotf_a", "sota_a",
    "rest_h", "rest_a", "n_h", "n_a",
    "moved_h", "moved_a", "season_prog",
    "mkt_h", "mkt_d", "mkt_a", "overround",
    "div", "tier",
]


@dataclass
class Team:
    elo: float = 1500.0
    att: float = 0.0
    dfn: float = 0.0
    gf: float = 1.3
    ga: float = 1.3
    sotf: float = 4.5
    sota: float = 4.5
    last: pd.Timestamp | None = None
    n: int = 0
    div: str | None = None
    moved: int = 0  # +1 promoted this season, -1 relegated, 0 unchanged
    season: int | None = None
    season_games: int = 0


@dataclass
class League:
    base: float = math.log(1.15)
    hadv: float = math.log(1.5 / 1.15)


@dataclass
class State:
    teams: dict = field(default_factory=dict)
    leagues: dict = field(default_factory=dict)

    def team(self, name: str) -> Team:
        if name not in self.teams:
            self.teams[name] = Team()
        return self.teams[name]

    def league(self, div: str) -> League:
        if div not in self.leagues:
            self.leagues[div] = League()
        return self.leagues[div]


def _dc_probs(lh: float, la: float) -> tuple[float, float, float]:
    g = np.arange(MAX_GOALS + 1)
    ph = np.exp(-lh) * lh ** g / np.array([math.factorial(int(k)) for k in g])
    pa = np.exp(-la) * la ** g / np.array([math.factorial(int(k)) for k in g])
    m = np.outer(ph, pa)
    m[0, 0] *= 1 - lh * la * DC_RHO
    m[0, 1] *= 1 + lh * DC_RHO
    m[1, 0] *= 1 + la * DC_RHO
    m[1, 1] *= 1 - DC_RHO
    m /= m.sum()
    return float(np.tril(m, -1).sum()), float(np.trace(m)), float(np.triu(m, 1).sum())


def _enter(t: Team, div: str, season: int) -> None:
    """Handle a team changing division (promotion/relegation) or a new season."""
    if t.season != season:
        t.season = season
        t.season_games = 0
        t.moved = 0
    if t.div is not None and t.div != div:
        step = TIER[t.div] - TIER[div]  # +1 means promoted to a higher tier
        if step:
            t.elo -= ELO_TIER_SHIFT * step
            t.att -= POIS_TIER_SHIFT * step
            t.dfn -= POIS_TIER_SHIFT * step
            t.moved = int(np.sign(step))
    t.div = div


def describe(state: State, div: str, season: int, date, home: str, away: str, avg) -> dict:
    """Feature row for one match, using only the current state."""
    th, ta = state.team(home), state.team(away)
    _enter(th, div, season)
    _enter(ta, div, season)
    lg = state.league(div)
    lam_h = math.exp(lg.base + lg.hadv + th.att - ta.dfn)
    lam_a = math.exp(lg.base + ta.att - th.dfn)
    dh, dd, da = _dc_probs(lam_h, lam_a)
    elo_diff = th.elo + ELO_HOME - ta.elo
    mh, md, ma, over = fair_probs(*avg)
    rest = lambda t: 14.0 if t.last is None else float(min((date - t.last).days, 30))
    return {
        "elo_diff": elo_diff,
        "elo_p_home": 1 / (1 + 10 ** (-elo_diff / 400)),
        "lam_h": lam_h, "lam_a": lam_a, "dc_h": dh, "dc_d": dd, "dc_a": da,
        "gf_h": th.gf, "ga_h": th.ga, "gf_a": ta.gf, "ga_a": ta.ga,
        "sotf_h": th.sotf, "sota_h": th.sota, "sotf_a": ta.sotf, "sota_a": ta.sota,
        "rest_h": rest(th), "rest_a": rest(ta),
        "n_h": min(th.n, 60), "n_a": min(ta.n, 60),
        "moved_h": th.moved, "moved_a": ta.moved,
        "season_prog": min((th.season_games + ta.season_games) / 2, 46) / 46,
        "mkt_h": float(mh), "mkt_d": float(md), "mkt_a": float(ma), "overround": float(over),
        "div": DIV_INDEX[div], "tier": TIER[div],
    }


def update(state: State, div: str, date, home: str, away: str, hg: int, ag: int, hst, ast) -> None:
    th, ta = state.team(home), state.team(away)
    lg = state.league(div)

    # Elo
    exp_h = 1 / (1 + 10 ** (-(th.elo + ELO_HOME - ta.elo) / 400))
    score = 1.0 if hg > ag else 0.5 if hg == ag else 0.0
    margin = math.log(abs(hg - ag) + 1) + 1
    delta = ELO_K * margin * (score - exp_h)
    th.elo += delta
    ta.elo -= delta

    # Dynamic Poisson attack/defence
    lam_h = math.exp(lg.base + lg.hadv + th.att - ta.dfn)
    lam_a = math.exp(lg.base + ta.att - th.dfn)
    eh, ea = hg - lam_h, ag - lam_a
    th.att += POIS_LR * eh
    ta.dfn -= POIS_LR * eh
    ta.att += POIS_LR * ea
    th.dfn -= POIS_LR * ea
    lg.base += 0.002 * (eh + ea)
    lg.hadv += 0.002 * (eh - ea)

    # Exponentially weighted form
    th.gf += EW * (hg - th.gf); th.ga += EW * (ag - th.ga)
    ta.gf += EW * (ag - ta.gf); ta.ga += EW * (hg - ta.ga)
    if not (pd.isna(hst) or pd.isna(ast)):
        th.sotf += EW * (hst - th.sotf); th.sota += EW * (ast - th.sota)
        ta.sotf += EW * (ast - ta.sotf); ta.sota += EW * (hst - ta.sota)

    for t in (th, ta):
        t.last = date
        t.n += 1
        t.season_games += 1


def build(matches: pd.DataFrame) -> tuple[pd.DataFrame, State]:
    """Feature table for every played match, plus the rating state after the last one."""
    state = State()
    rows = []
    cols = ["div", "season", "date", "home", "away", "hg", "ag", "hst", "ast", "avg_h", "avg_d", "avg_a"]
    # Games on the same date can kick off at the same time, and the rows carry no kick-off time,
    # so every game of a date is described before any of that date's results is applied.
    # Otherwise the shared league ratings (base rate, home advantage) would leak one game's
    # result into another game played that day.
    pending = []
    for div, season, date, home, away, hg, ag, hst, ast, oh, od, oa in matches[cols].itertuples(index=False):
        if pending and date != pending[0][1]:
            for p in pending:
                update(state, *p)
            pending = []
        rows.append(describe(state, div, season, date, home, away, (oh, od, oa)))
        pending.append((div, date, home, away, hg, ag, hst, ast))
    for p in pending:
        update(state, *p)
    feats = pd.DataFrame(rows, index=matches.index)
    return pd.concat([matches, feats.drop(columns=["div"]).assign(div_i=feats["div"])], axis=1), state


def feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    x = df.rename(columns={"div_i": "div_feat"}) if "div_i" in df else df
    cols = [("div_feat" if c == "div" else c) for c in FEATURES]
    out = x[cols].copy()
    out.columns = FEATURES
    return out.astype(float)

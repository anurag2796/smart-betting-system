"""Load Football-Data.co.uk CSVs into one tidy match table.

Every row keeps the pre-match prices (what you could bet at) and, where the
season has them, Pinnacle's closing prices (what the market settled on). The
closing line is the yardstick for judging whether a bet had real value.
"""
from __future__ import annotations

import glob
import os

import numpy as np
import pandas as pd

LEAGUES = {
    # code: (name, api-football id, country, tier)
    "E0": ("Premier League", 39, "England", 1),
    "E1": ("Championship", 40, "England", 2),
    "SP1": ("La Liga", 140, "Spain", 1),
    "SP2": ("Segunda Division", 141, "Spain", 2),
    "D1": ("Bundesliga", 78, "Germany", 1),
    "D2": ("2. Bundesliga", 79, "Germany", 2),
    "I1": ("Serie A", 135, "Italy", 1),
    "I2": ("Serie B", 136, "Italy", 2),
    "F1": ("Ligue 1", 61, "France", 1),
    "F2": ("Ligue 2", 62, "France", 2),
}

DIV_INDEX = {code: i for i, code in enumerate(LEAGUES)}
COUNTRY = {code: v[2] for code, v in LEAGUES.items()}
TIER = {code: v[3] for code, v in LEAGUES.items()}

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HIST_DIR = os.path.join(ROOT, "data", "historical")
FIXTURES_CSV = os.path.join(ROOT, "data", "fixtures.csv")


def _first(df: pd.DataFrame, names: list[str]) -> pd.Series:
    """First non-empty value across the named columns, row by row."""
    out = pd.Series(np.nan, index=df.index, dtype=float)
    for name in names:
        if name in df.columns:
            col = pd.to_numeric(df[name], errors="coerce")
            out = out.fillna(col)
    return out


def _read(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="latin-1", on_bad_lines="skip")
    df.columns = [c.strip().lstrip("﻿").lstrip("ï»¿") for c in df.columns]
    return df


def _prices(df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(index=df.index)
    for side, s in (("h", "H"), ("d", "D"), ("a", "A")):
        # Market consensus before kick-off (model input).
        out[f"avg_{side}"] = _first(df, [f"Avg{s}", f"BbAv{s}", f"B365{s}", f"PS{s}", f"BW{s}", f"WH{s}"])
        # A price a bettor could really take at one book (bet placement).
        out[f"book_{side}"] = _first(df, [f"B365{s}", f"Avg{s}", f"BbAv{s}", f"BW{s}", f"WH{s}"])
        # Best price across books (line shopping, optimistic).
        out[f"max_{side}"] = _first(df, [f"Max{s}", f"BbMx{s}", f"B365{s}"])
        # Sharp reference before kick-off: Pinnacle, else Betfair exchange.
        out[f"sharp_{side}"] = _first(df, [f"PS{s}", f"BFE{s}"])
        # Closing line: Pinnacle, else Betfair exchange, else market average.
        out[f"close_{side}"] = _first(df, [f"PSC{s}", f"BFEC{s}", f"AvgC{s}", f"B365C{s}"])
    out["sharp_src"] = np.where(_first(df, ["PSH"]).notna(), "pinnacle",
                                np.where(_first(df, ["BFEH"]).notna(), "betfair", None))
    return out


def _dates(df: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(df["Date"].astype(str), dayfirst=True, format="mixed", errors="coerce")


def load_matches(hist_dir: str = HIST_DIR) -> pd.DataFrame:
    frames = []
    for path in sorted(glob.glob(os.path.join(hist_dir, "*.csv"))):
        code, season = os.path.basename(path)[:-4].split("_")
        if code not in LEAGUES:
            continue
        df = _read(path)
        if "HomeTeam" not in df.columns:
            continue
        base = pd.DataFrame(
            {
                "div": code,
                "season": 2000 + int(season[:2]),
                "date": _dates(df),
                "home": df["HomeTeam"].astype(str).str.strip(),
                "away": df["AwayTeam"].astype(str).str.strip(),
                "hg": pd.to_numeric(df.get("FTHG"), errors="coerce"),
                "ag": pd.to_numeric(df.get("FTAG"), errors="coerce"),
                "hst": pd.to_numeric(df.get("HST"), errors="coerce") if "HST" in df else np.nan,
                "ast": pd.to_numeric(df.get("AST"), errors="coerce") if "AST" in df else np.nan,
            }
        )
        frames.append(pd.concat([base, _prices(df)], axis=1))
    m = pd.concat(frames, ignore_index=True)
    m = m.dropna(subset=["date", "hg", "ag"])
    m = m[(m.home != "nan") & (m.away != "nan")]
    m["hg"] = m.hg.astype(int)
    m["ag"] = m.ag.astype(int)
    m["res"] = np.where(m.hg > m.ag, 0, np.where(m.hg == m.ag, 1, 2))  # 0=H 1=D 2=A
    m = m.drop_duplicates(subset=["date", "home", "away"])
    return m.sort_values(["date", "div", "home"]).reset_index(drop=True)


def load_fixtures(path: str = FIXTURES_CSV) -> pd.DataFrame:
    """Upcoming matches with pre-match prices (no results yet)."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return pd.DataFrame()
    df = _read(path)
    df = df[df["Div"].isin(LEAGUES)]
    if df.empty:
        return pd.DataFrame()
    base = pd.DataFrame(
        {
            "div": df["Div"],
            "date": _dates(df),
            "time": df.get("Time", pd.Series("", index=df.index)).astype(str),
            "home": df["HomeTeam"].astype(str).str.strip(),
            "away": df["AwayTeam"].astype(str).str.strip(),
        }
    )
    out = pd.concat([base, _prices(df)], axis=1)
    out["season"] = np.where(out.date.dt.month >= 7, out.date.dt.year, out.date.dt.year - 1)
    return out.sort_values(["date", "div"]).reset_index(drop=True)


def fair_probs(h, d, a):
    """Remove the bookmaker margin proportionally; returns (ph, pd, pa, overround)."""
    h, d, a = (np.asarray(x, dtype=float) for x in (h, d, a))
    inv = np.stack([1 / h, 1 / d, 1 / a])
    total = inv.sum(axis=0)
    p = inv / total
    return p[0], p[1], p[2], total


def load_local_soccerdata_index(soccerdata_root: str | None = None) -> dict[str, list[str]]:
    """Read-only discovery bridge into the local soccerdata cache (no network calls)."""
    root = soccerdata_root or os.environ.get("SOCCERDATA_DIR") or os.path.join(os.path.expanduser("~"), "soccerdata", "data")
    index: dict[str, list[str]] = {}
    if not os.path.isdir(root):
        return index
    for provider in ("FotMob", "Sofascore", "WhoScored"):
        pdir = os.path.join(root, provider)
        if not os.path.isdir(pdir):
            continue
        files: list[str] = []
        for dirpath, _dirnames, filenames in os.walk(pdir):
            for fn in sorted(filenames):
                if fn.endswith((".json", ".csv", ".parquet", ".html")):
                    files.append(os.path.join(dirpath, fn))
        if files:
            index[provider] = files
    return index

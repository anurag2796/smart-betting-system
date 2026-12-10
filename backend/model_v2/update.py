"""Download the latest results and fixtures, then retrain.

Usage:
  python -m backend.model_v2.update            # current season + fixtures, then retrain
  python -m backend.model_v2.update --all      # every season since 2005/06 (first run)
  python -m backend.model_v2.update --no-train
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import time

import requests

from .data import FIXTURES_CSV, HIST_DIR, LEAGUES

BASE = "https://football-data.co.uk"  # www. redirects here
FIRST_SEASON = 2005


def season_code(start_year: int) -> str:
    return f"{start_year % 100:02d}{(start_year + 1) % 100:02d}"


def current_season(today: dt.date | None = None) -> int:
    today = today or dt.date.today()
    return today.year if today.month >= 7 else today.year - 1


def _get(url: str, path: str, tries: int = 3) -> bool:
    for attempt in range(tries):
        try:
            r = requests.get(url, timeout=60, headers={"User-Agent": "smart-betting-system/2"})
            if r.status_code == 404:
                return False
            r.raise_for_status()
            if len(r.content) < 200:
                raise ValueError("empty file")
            tmp = path + ".part"
            with open(tmp, "wb") as f:
                f.write(r.content)
            os.replace(tmp, path)
            return True
        except Exception as e:  # network blips and rate limits
            if attempt == tries - 1:
                print(f"  failed {url}: {e}")
                return False
            time.sleep(2 * (attempt + 1))
    return False


def download(all_seasons: bool = False) -> dict:
    os.makedirs(HIST_DIR, exist_ok=True)
    now = current_season()
    seasons = range(FIRST_SEASON, now + 1) if all_seasons else range(now - 1, now + 1)
    got, failed = 0, []
    for code in LEAGUES:
        for year in seasons:
            s = season_code(year)
            path = os.path.join(HIST_DIR, f"{code}_{s}.csv")
            if all_seasons and year < now - 1 and os.path.exists(path) and os.path.getsize(path) > 200:
                continue  # finished seasons do not change
            if _get(f"{BASE}/mmz4281/{s}/{code}.csv", path):
                got += 1
            else:
                failed.append(f"{code}_{s}")
            time.sleep(0.5)
    fixtures_ok = _get(f"{BASE}/fixtures.csv", FIXTURES_CSV)
    return {"files_updated": got, "failed": failed, "fixtures": fixtures_ok}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="download every season since 2005/06")
    ap.add_argument("--no-train", action="store_true")
    args = ap.parse_args()
    print(download(args.all))
    if not args.no_train:
        from .train import main as train_main
        train_main()
    from .ledger import run as ledger_run
    print(ledger_run())


if __name__ == "__main__":
    main()

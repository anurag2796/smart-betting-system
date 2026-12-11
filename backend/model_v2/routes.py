"""API for the v2 model: report, upcoming predictions, and refresh."""
from __future__ import annotations

import asyncio
import json
import os
import threading
import logging
import time

from fastapi import APIRouter, HTTPException

from .train import OUT_DIR

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v2", tags=["model-v2"])

_refresh = {"running": False, "started": None, "finished": None, "result": None, "error": None}
_lock = threading.Lock()


def _read(name: str) -> dict:
    path = os.path.join(OUT_DIR, name)
    if not os.path.exists(path):
        raise HTTPException(404, f"{name} not found: run `python -m backend.model_v2.update` first")
    with open(path) as f:
        return json.load(f)


def load_predictions() -> list:
    try:
        return _read("predictions.json")["fixtures"]
    except HTTPException:
        return []


def live_rows(limit: int = 30) -> list:
    """Upcoming fixtures in the shape the dashboard's live odds table expects."""
    rows = []
    for f in load_predictions()[:limit]:
        p, o = f["prob"], f["odds"]
        sharp, model = f.get("sharp_value"), f.get("model_value")
        pick = sharp if sharp and sharp["bet"] else model if model and model["bet"] else None
        side = {"home": f["home"], "draw": "Draw", "away": f["away"]}
        rows.append({
            "match": f"{f['home']} vs {f['away']}",
            "match_id": f"{f['date']}:{f['home']}:{f['away']}",
            "league": f["league"], "kickoff": f"{f['date']} {f['time']}".strip(),
            "home_odds": o["home"], "draw_odds": o["draw"], "away_odds": o["away"],
            "odds": " | ".join(f"{x:.2f}" if x else "-" for x in (o["home"], o["draw"], o["away"])),
            "ai_prob": f"{p['home']:.2f} | {p['draw']:.2f} | {p['away']:.2f}",
            "edge": pick["ev"] if pick else max((v["ev"] for v in (sharp, model) if v), default=0.0),
            "ev": f"{pick['pick'].upper()} {pick['ev']:+.1%} @ {pick['price']:.2f}" if pick else "no value",
            "recommendation": f"VIRTUAL BET {side[pick['pick']]} ({pick['stake']:.0f} of 1000)" if pick else "NO BET",
        })
    return rows


@router.get("/report")
def report(full: bool = False):
    r = _read("report.json")
    if not full:
        for s in r.get("strategies", {}).values():
            s.pop("rule_grid_validation", None)
    return r


@router.get("/predictions")
def predictions(only_bets: bool = False):
    p = _read("predictions.json")
    if only_bets:
        p["fixtures"] = [f for f in p["fixtures"]
                         if any(f.get(k) and f[k]["bet"] for k in ("model_value", "sharp_value"))]
    return p


def _run_refresh(all_seasons: bool) -> None:
    from .train import main as train_main
    from .update import download
    try:
        from .ledger import run as ledger_run
        result = download(all_seasons)
        train_main()
        result.update(ledger_run())
        _refresh["result"] = result
    except Exception:
        logger.exception("model_v2 refresh failed")
        _refresh["error"] = "refresh failed; see the server log"
    finally:
        _refresh["running"] = False
        _refresh["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")


@router.post("/refresh")
async def refresh(all_seasons: bool = False):
    with _lock:
        if _refresh["running"]:
            return {"status": "already running", **_refresh}
        _refresh.update(running=True, started=time.strftime("%Y-%m-%d %H:%M:%S"), finished=None, result=None, error=None)
    asyncio.get_running_loop().run_in_executor(None, _run_refresh, all_seasons)
    return {"status": "started", **_refresh}


@router.get("/refresh/status")
def refresh_status():
    return _refresh


@router.get("/wallet")
def wallet():
    """The System paper-trading wallet (virtual money) and its bet counts."""
    from sqlalchemy import func, select

    from ..database import Bet, SyncSessionLocal, Wallet
    from .train import START_BANK
    SETTLED = ("WON", "LOST", "CASHOUT")  # a CANCELLED bet was refunded, so it never settled
    with SyncSessionLocal() as s:
        w = s.execute(select(Wallet).where(Wallet.owner == "System")).scalars().first()
        pending = s.scalar(select(func.count(Bet.id)).where(Bet.source == "System", Bet.status == "PENDING")) or 0
        settled = s.scalar(select(func.count(Bet.id)).where(Bet.source == "System", Bet.status.in_(SETTLED))) or 0
        profit = s.scalar(select(func.sum(Bet.profit)).where(Bet.source == "System", Bet.status.in_(SETTLED))) or 0.0
    return {"balance": w.balance if w else START_BANK, "start": START_BANK,
            "pending": pending, "settled": settled, "profit": round(profit, 2)}

import asyncio
import json
import logging
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional, Tuple

import polars as pl
import redis.asyncio as redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
MODEL_PATH = os.getenv("MODEL_PATH", "model.json")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("quant_engine")


def _dixon_coles_tau(hg: int, ag: int, lam: float, mu: float, rho: float) -> float:
    if hg == 0 and ag == 0:
        return 1.0 - lam * mu * rho
    if hg == 0 and ag == 1:
        return 1.0 + lam * rho
    if hg == 1 and ag == 0:
        return 1.0 + mu * rho
    if hg == 1 and ag == 1:
        return 1.0 - rho
    return 1.0


def dixon_coles_1x2(
    home_xg: float,
    away_xg: float,
    rho: float = -0.10,
    max_goals: int = 8,
) -> Dict[str, float]:
    """Deterministic Dixon-Coles + xG match probability estimator (no random draws)."""
    lam = max(0.05, float(home_xg))
    mu = max(0.05, float(away_xg))
    # Clamp rho to keep tau >= 0 for low-scoring cells.
    rho_min = max(-1.0 / (lam * mu + 1e-9), -1.0)
    rho_eff = max(min(rho, 0.25), rho_min * 0.95)

    p_h = 0.0
    p_d = 0.0
    p_a = 0.0
    total = 0.0
    for hg in range(max_goals + 1):
        ph = math.exp(-lam) * (lam ** hg) / math.factorial(hg)
        for ag in range(max_goals + 1):
            pa = math.exp(-mu) * (mu ** ag) / math.factorial(ag)
            tau = max(0.0, _dixon_coles_tau(hg, ag, lam, mu, rho_eff))
            cell = ph * pa * tau
            total += cell
            if hg > ag:
                p_h += cell
            elif hg == ag:
                p_d += cell
            else:
                p_a += cell
    if total <= 0:
        return {"H": 1.0 / 3.0, "D": 1.0 / 3.0, "A": 1.0 / 3.0}
    return {"H": p_h / total, "D": p_d / total, "A": p_a / total}


def estimate_match_probs(match: dict) -> Optional[Dict[str, float]]:
    """Estimate deterministic 1X2 probabilities from explicit xG stats.

    Returns None (fail-closed) when xG inputs are missing so no fabricated
    random probability ever generates a signal.
    """
    home_xg = match.get("home_xg")
    away_xg = match.get("away_xg")
    if home_xg is None or away_xg is None:
        return None
    try:
        hx, ax = float(home_xg), float(away_xg)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(hx) and math.isfinite(ax) and hx > 0 and ax > 0):
        return None
    return dixon_coles_1x2(hx, ax)


def check_model_artifact(path: Optional[str] = None) -> Tuple[bool, str]:
    """Quarantine missing model artifacts fail-closed instead of silent fallback."""
    target = Path(path or MODEL_PATH)
    if not target.exists() or target.stat().st_size == 0:
        return False, f"model_artifact_quarantined:missing:{target}"
    return True, "ok"


class QuantEngine:
    def __init__(self, require_model_artifact: bool = False):
        self.redis = redis.from_url(REDIS_URL, decode_responses=True)
        self.last_id = "$"
        self.model_ready, self.model_status = check_model_artifact(MODEL_PATH)
        if require_model_artifact and not self.model_ready:
            raise FileNotFoundError(self.model_status)
        if not self.model_ready:
            logger.warning(f"QuantEngine model artifact unavailable ({self.model_status}); using xG Dixon-Coles only.")

    async def start(self):
        logger.info("Starting Quant Engine Service...")
        try:
            while True:
                await self.process_stream()
        except asyncio.CancelledError:
            logger.info("Quant Engine stopping...")
        finally:
            await self.cleanup()

    async def cleanup(self):
        await self.redis.close()

    async def process_stream(self):
        streams = await self.redis.xread({"odds_stream": self.last_id}, count=1, block=5000)
        if not streams:
            return
        for _stream_name, messages in streams:
            for message_id, data in messages:
                self.last_id = message_id
                await self.analyze_market(data)

    async def analyze_market(self, payload):
        try:
            raw_data = payload.get("data")
            if not raw_data:
                return

            matches = json.loads(raw_data)
            logger.info(f"Analyzing {len(matches)} matches...")
            _df = pl.DataFrame(matches)

            for match in matches:
                probs = estimate_match_probs(match)
                if probs is None:
                    logger.info(f"Skipping match {match.get('id')}: missing xG inputs (fail-closed)")
                    continue
                home_prob = probs["H"]

                home_odds = None
                try:
                    outcomes = match["bookmakers"][0]["markets"][0]["outcomes"]
                    home_outcome = next((o for o in outcomes if o["name"] == match["home_team"]), None)
                    if home_outcome:
                        home_odds = float(home_outcome["price"])
                except (KeyError, IndexError, TypeError, ValueError):
                    home_odds = None

                if home_odds is None or not math.isfinite(home_odds) or home_odds <= 1.0:
                    continue

                ev = (home_prob * home_odds) - 1.0
                if ev > 0.05:
                    signal = {
                        "match_id": match["id"],
                        "selection": match["home_team"],
                        "odds": home_odds,
                        "model_prob": round(home_prob, 6),
                        "edge": round(ev, 6),
                        "model_source": "dixon_coles_xg",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                    await self.redis.publish("bet_signals", json.dumps(signal))
                    logger.info(f"Signal Found: {signal}")

        except Exception as e:
            logger.error(f"Error in analysis: {e}")


if __name__ == "__main__":
    engine = QuantEngine()
    try:
        asyncio.run(engine.start())
    except KeyboardInterrupt:
        pass

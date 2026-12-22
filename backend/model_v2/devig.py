"""Bookmaker margin removal (de-vigging) helpers: Proportional, Power, and Shin.

All methods accept positive decimal odds (> 1.0) and return fair probabilities
that sum to 1.0 (strictly inside (0, 1)) along with the bookmaker overround.
"""
from __future__ import annotations

import math
from typing import Iterable, Tuple

import numpy as np
from scipy.optimize import brentq


def _validate_odds(odds: Iterable[float]) -> np.ndarray:
    arr = np.asarray(list(odds), dtype=float)
    if arr.size < 2:
        raise ValueError("at least 2 outcomes are required to de-vig odds")
    if not np.all(np.isfinite(arr)) or np.any(arr <= 1.0):
        raise ValueError("all decimal odds must be finite and strictly > 1.0")
    return arr


def devig_proportional(odds: Iterable[float]) -> Tuple[np.ndarray, float]:
    """Basic multiplicative normalization: p_i = (1 / o_i) / sum(1 / o_j)."""
    arr = _validate_odds(odds)
    inv = 1.0 / arr
    overround = float(inv.sum())
    return inv / overround, overround


def devig_power(odds: Iterable[float]) -> Tuple[np.ndarray, float]:
    """Power (Clarke et al. 2017) de-vigging solving sum((1 / o_i)^k) = 1.

    Corrects favorite-longshot bias by penalizing longshot implied probs more
    heavily than favorites.
    """
    arr = _validate_odds(odds)
    inv = 1.0 / arr
    overround = float(inv.sum())
    if math.isclose(overround, 1.0, abs_tol=1e-12):
        return inv / overround, overround

    def residual(k: float) -> float:
        return float(np.sum(np.power(inv, k)) - 1.0)

    # Monotonically decreasing in k since 0 < inv_i < 1.
    lo, hi = 0.05, 10.0
    while residual(lo) < 0 and lo > 1e-6:
        lo *= 0.5
    while residual(hi) > 0 and hi < 1e4:
        hi *= 2.0
    k_star = brentq(residual, lo, hi, xtol=1e-12, maxiter=200)
    fair = np.power(inv, k_star)
    fair = fair / fair.sum()
    return fair, overround


def devig_shin(odds: Iterable[float]) -> Tuple[np.ndarray, float]:
    """Shin (1991/1993) insider-trading de-vigging solving for proportion z in [0, 1).

    For two-outcome markets, solves the closed-form / bounded root equation;
    for N-outcome markets, finds z via Brent's method such that sum(p_i(z)) = 1.
    """
    arr = _validate_odds(odds)
    inv = 1.0 / arr
    overround = float(inv.sum())
    if overround <= 1.0 + 1e-12:
        return inv / overround, overround

    def shin_probs(z: float) -> np.ndarray:
        disc = np.square(z) + 4.0 * (1.0 - z) * np.square(inv) / overround
        return (np.sqrt(disc) - z) / (2.0 * (1.0 - z))

    def residual(z: float) -> float:
        return float(np.sum(shin_probs(z)) - 1.0)

    # As z -> 0+, sum(p_i) -> sqrt(sum(inv^2 / S)) ... check bracket safely.
    lo, hi = 0.0, 1.0 - 1e-9
    r_lo = residual(lo)
    r_hi = residual(hi)
    if r_lo * r_hi > 0:
        # Degenerate extreme book: fall back to power de-vig deterministically.
        return devig_power(arr)
    z_star = brentq(residual, lo, hi, xtol=1e-12, maxiter=200)
    fair = shin_probs(z_star)
    fair = fair / fair.sum()
    return fair, overround


def devig(odds: Iterable[float], method: str = "power") -> Tuple[np.ndarray, float]:
    """Dispatch de-vigging by method name ('power', 'shin', or 'proportional')."""
    key = method.strip().lower()
    if key == "power":
        return devig_power(odds)
    if key == "shin":
        return devig_shin(odds)
    if key in ("proportional", "multiplicative"):
        return devig_proportional(odds)
    raise ValueError(f"unknown de-vig method: {method!r}")


def clv_against_fair(odds_taken: float, closing_odds: Iterable[float], outcome_idx: int, method: str = "power") -> float:
    """Compute de-vigged Closing Line Value: (odds_taken * p_fair_close) - 1.

    Positive CLV means the taken price beat the de-vigged closing consensus.
    """
    if not math.isfinite(odds_taken) or odds_taken <= 1.0:
        raise ValueError("odds_taken must be finite and > 1.0")
    fair_probs, _ = devig(closing_odds, method=method)
    if not (0 <= outcome_idx < fair_probs.size):
        raise IndexError(f"outcome_idx {outcome_idx} out of range for {fair_probs.size} outcomes")
    return float(odds_taken * fair_probs[outcome_idx] - 1.0)

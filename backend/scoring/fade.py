"""
Fade signal engine.
Compares open market implied probabilities against historical calibration
curves to surface mispriced contracts.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Optional

from .calibration import CalibrationResult, BinStats

logger = logging.getLogger(__name__)

MIN_COMPARABLES = 30        # minimum historical comparables to flag
MIN_FADE_DELTA = 0.10       # minimum absolute fade delta to surface signal


@dataclass
class FadeSignal:
    platform: str
    platform_id: str
    question: str
    category: str
    implied_prob: float
    historical_resolution_rate: float
    fade_delta: float           # resolution_rate - implied_prob
    fade_confidence: float      # min(n_comparables / 100, 1.0)
    fade_score: float           # fade_delta * fade_confidence
    n_comparables: int
    direction: str              # "overpriced" | "underpriced"


def generate_fade_signals(
    open_markets: list[dict],
    calibration_results: list[CalibrationResult],
    min_fade_delta: float = MIN_FADE_DELTA,
    min_comparables: int = MIN_COMPARABLES,
) -> list[FadeSignal]:
    """
    For each open market, look up the calibration curve for that
    platform-category pair and compute a fade signal.

    Args:
        open_markets: list of dicts with keys:
            platform, platform_id, question, category, implied_prob
        calibration_results: output of compute_all_calibrations
        min_fade_delta: absolute threshold to surface a signal
        min_comparables: minimum historical comparables in matching bin
    """
    # Build lookup: (platform, category) -> CalibrationResult
    cal_index: dict[tuple[str, str], CalibrationResult] = {}
    for cr in calibration_results:
        cal_index[(cr.platform, cr.category)] = cr

    signals: list[FadeSignal] = []

    for market in open_markets:
        platform = market["platform"]
        category = market["category"]
        implied_prob = market["implied_prob"]
        question = market.get("question", "")
        platform_id = market.get("platform_id", "")

        cal = cal_index.get((platform, category))
        if cal is None:
            # Try with "other" category as fallback
            cal = cal_index.get((platform, "other"))
        if cal is None:
            continue

        bin_stat = _find_bin(cal.bins, implied_prob)
        if bin_stat is None:
            continue

        if math.isnan(bin_stat.resolution_rate):
            continue

        if bin_stat.n < min_comparables:
            continue

        fade_delta = bin_stat.resolution_rate - implied_prob
        fade_confidence = min(bin_stat.n / 100.0, 1.0)
        fade_score = fade_delta * fade_confidence

        if abs(fade_delta) < min_fade_delta:
            continue

        signals.append(FadeSignal(
            platform=platform,
            platform_id=platform_id,
            question=question,
            category=category,
            implied_prob=implied_prob,
            historical_resolution_rate=bin_stat.resolution_rate,
            fade_delta=fade_delta,
            fade_confidence=fade_confidence,
            fade_score=fade_score,
            n_comparables=bin_stat.n,
            direction="underpriced" if fade_delta > 0 else "overpriced",
        ))

    # Sort by absolute fade score descending
    signals.sort(key=lambda s: abs(s.fade_score), reverse=True)
    return signals


def _find_bin(bins: list[BinStats], prob: float) -> Optional[BinStats]:
    """Find the calibration bin that contains `prob`."""
    for b in bins:
        if b.bin_lower <= prob < b.bin_upper:
            return b
    # Edge case: prob == 1.0 goes into the last bin
    if prob == 1.0 and bins:
        return bins[-1]
    return None

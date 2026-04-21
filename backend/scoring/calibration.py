"""
Calibration scoring engine.
Computes Brier scores, ECE, MCE, overconfidence index, and calibration curves
per platform-category pair.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)

N_BINS = 10  # deciles: 0-10%, 10-20%, ..., 90-100%
MIN_BIN_COMPARABLES = 5  # minimum markets per bin for a bin to be reported


@dataclass
class BinStats:
    bin_lower: float
    bin_upper: float
    avg_prob: float          # mean implied probability of markets in bin
    resolution_rate: float   # empirical YES rate
    n: int                   # count of markets in bin


@dataclass
class CalibrationResult:
    platform: str
    category: str
    n_markets: int
    brier_score: float
    ece: float                   # Expected Calibration Error
    mce: float                   # Maximum Calibration Error
    overconfidence_index: float  # signed avg deviation in 70-90% range
    bins: list[BinStats]
    trailing_12m_brier: Optional[float] = None
    trailing_12m_ece: Optional[float] = None


def compute_calibration(
    implied_probs: list[float],
    outcomes: list[bool],
    timestamps: list[float] | None = None,
    platform: str = "",
    category: str = "",
) -> CalibrationResult:
    """
    Core calibration computation.

    Args:
        implied_probs: probability at market close, 0..1
        outcomes: True=YES, False=NO
        timestamps: unix timestamps of market close (for trailing 12m split)
        platform: label string
        category: label string
    """
    probs = np.array(implied_probs, dtype=float)
    outs = np.array(outcomes, dtype=float)
    n = len(probs)

    if n == 0:
        return CalibrationResult(
            platform=platform, category=category, n_markets=0,
            brier_score=float("nan"), ece=float("nan"), mce=float("nan"),
            overconfidence_index=float("nan"), bins=[],
        )

    # Brier score
    brier = float(np.mean((probs - outs) ** 2))

    # Build calibration bins
    bin_edges = np.linspace(0.0, 1.0, N_BINS + 1)
    bin_indices = np.digitize(probs, bin_edges[1:-1])  # 0..N_BINS-1

    bins: list[BinStats] = []
    weighted_abs_dev = 0.0
    total_weight = 0.0
    max_abs_dev = 0.0
    overconf_devs = []

    for b in range(N_BINS):
        mask = bin_indices == b
        n_bin = int(mask.sum())
        if n_bin < MIN_BIN_COMPARABLES:
            # Still add the bin for plotting but mark it sparse
            bins.append(BinStats(
                bin_lower=bin_edges[b],
                bin_upper=bin_edges[b + 1],
                avg_prob=float((bin_edges[b] + bin_edges[b + 1]) / 2),
                resolution_rate=float("nan"),
                n=n_bin,
            ))
            continue

        avg_prob = float(probs[mask].mean())
        res_rate = float(outs[mask].mean())
        abs_dev = abs(avg_prob - res_rate)

        bins.append(BinStats(
            bin_lower=float(bin_edges[b]),
            bin_upper=float(bin_edges[b + 1]),
            avg_prob=avg_prob,
            resolution_rate=res_rate,
            n=n_bin,
        ))

        weight = n_bin / n
        weighted_abs_dev += weight * abs_dev
        total_weight += weight
        if abs_dev > max_abs_dev:
            max_abs_dev = abs_dev

        # Overconfidence index: 70-90% bin (bins 7 and 8)
        if bin_edges[b] >= 0.70 and bin_edges[b + 1] <= 0.90:
            # Positive = overpriced (market says 80%, only resolves 65%)
            overconf_devs.append(avg_prob - res_rate)

    ece = float(weighted_abs_dev) if total_weight > 0 else float("nan")
    mce = float(max_abs_dev)
    overconf_index = float(np.mean(overconf_devs)) if overconf_devs else float("nan")

    # Trailing 12-month split
    trailing_brier = None
    trailing_ece = None
    if timestamps is not None and len(timestamps) == n:
        ts = np.array(timestamps, dtype=float)
        import time
        cutoff = time.time() - 365 * 86400
        mask_12m = ts >= cutoff
        if mask_12m.sum() >= 10:
            t_result = compute_calibration(
                probs[mask_12m].tolist(),
                outs[mask_12m].tolist(),
            )
            trailing_brier = t_result.brier_score
            trailing_ece = t_result.ece

    return CalibrationResult(
        platform=platform,
        category=category,
        n_markets=n,
        brier_score=brier,
        ece=ece,
        mce=mce,
        overconfidence_index=overconf_index,
        bins=bins,
        trailing_12m_brier=trailing_brier,
        trailing_12m_ece=trailing_ece,
    )


def compute_all_calibrations(
    markets: list[dict],
) -> list[CalibrationResult]:
    """
    Compute calibration for all platform-category pairs.

    Args:
        markets: list of dicts with keys:
            platform, category, implied_prob, resolved_yes, closed_at_ts
    """
    from collections import defaultdict
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)

    for m in markets:
        key = (m["platform"], m["category"])
        groups[key].append(m)

    results = []
    for (platform, category), group in groups.items():
        probs = [m["implied_prob"] for m in group]
        outcomes = [bool(m["resolved_yes"]) for m in group]
        timestamps = [m.get("closed_at_ts") for m in group]
        if any(t is None for t in timestamps):
            timestamps = None

        result = compute_calibration(
            probs, outcomes, timestamps, platform=platform, category=category
        )
        results.append(result)
        logger.info(
            "Calibrated %s/%s: n=%d brier=%.4f ece=%.4f",
            platform, category, result.n_markets, result.brier_score, result.ece
        )

    return results

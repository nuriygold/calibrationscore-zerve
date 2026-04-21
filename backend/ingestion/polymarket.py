"""
Polymarket ingestion worker.
Pulls resolved markets from gamma.polymarket.com and normalizes to unified schema.
"""

import os
import time
import logging
from datetime import datetime, timezone
from typing import Iterator
import requests

from .schema import NormalizedMarket, Platform

logger = logging.getLogger(__name__)

BASE_URL = "https://gamma-api.polymarket.com"
RESOLVED_ENDPOINT = f"{BASE_URL}/markets"
PAGE_SIZE = 100


def fetch_resolved_markets(
    months_back: int = 24,
    min_volume_usd: float = 500.0,
) -> Iterator[NormalizedMarket]:
    """
    Pull all resolved Polymarket binary markets from the past `months_back` months.
    Filters out thin markets below `min_volume_usd`.
    """
    cutoff_ts = int(
        (datetime.now(timezone.utc).timestamp()) - (months_back * 30 * 86400)
    )
    offset = 0

    while True:
        try:
            resp = requests.get(
                RESOLVED_ENDPOINT,
                params={
                    "closed": "true",
                    "limit": PAGE_SIZE,
                    "offset": offset,
                    "order": "end_date_max",
                    "ascending": "false",
                },
                timeout=30,
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Polymarket fetch error at offset %d: %s", offset, e)
            time.sleep(5)
            continue

        markets = resp.json()
        if not markets:
            break

        for m in markets:
            try:
                nm = _normalize(m, min_volume_usd)
                if nm is not None:
                    yield nm
            except Exception as e:
                logger.warning("Polymarket normalize error for market %s: %s", m.get("id"), e)

        # Check if we've gone past the cutoff
        last_end = markets[-1].get("end_date_max")
        if last_end and _parse_ts(last_end) < cutoff_ts:
            break

        offset += PAGE_SIZE
        time.sleep(0.5)


def fetch_open_markets() -> Iterator[NormalizedMarket]:
    """Pull currently active Polymarket markets for fade signal evaluation."""
    offset = 0
    while True:
        try:
            resp = requests.get(
                RESOLVED_ENDPOINT,
                params={
                    "closed": "false",
                    "active": "true",
                    "limit": PAGE_SIZE,
                    "offset": offset,
                },
                timeout=30,
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Polymarket open fetch error: %s", e)
            break

        markets = resp.json()
        if not markets:
            break

        for m in markets:
            try:
                nm = _normalize_open(m)
                if nm is not None:
                    yield nm
            except Exception as e:
                logger.warning("Polymarket open normalize error: %s", e)

        offset += PAGE_SIZE
        time.sleep(0.5)


def _normalize(raw: dict, min_volume: float) -> NormalizedMarket | None:
    """Convert a raw Polymarket resolved market to NormalizedMarket."""
    # Only binary markets
    outcomes = raw.get("outcomes", [])
    if len(outcomes) != 2:
        return None

    # Resolution check
    resolution = raw.get("resolution")
    if resolution not in ("yes", "no", "YES", "NO"):
        return None

    # Volume filter
    volume = float(raw.get("volumeNum", 0) or 0)
    if volume < min_volume:
        return None

    # Implied probability at close: use outcomePrices
    outcome_prices = raw.get("outcomePrices")
    if not outcome_prices:
        return None
    try:
        prices = [float(p) for p in outcome_prices]
    except (TypeError, ValueError):
        return None
    implied_prob = prices[0]  # first outcome is YES

    closed_at_str = raw.get("end_date_max") or raw.get("endDate")
    if not closed_at_str:
        return None

    return NormalizedMarket(
        platform=Platform.POLYMARKET,
        platform_id=str(raw.get("id", "")),
        question=raw.get("question", ""),
        category="",  # filled by classifier
        implied_prob=implied_prob,
        resolved_yes=(resolution.lower() == "yes"),
        closed_at=datetime.fromtimestamp(_parse_ts(closed_at_str), tz=timezone.utc),
        volume_usd=volume,
        is_resolved=True,
    )


def _normalize_open(raw: dict) -> NormalizedMarket | None:
    outcome_prices = raw.get("outcomePrices")
    if not outcome_prices:
        return None
    try:
        prices = [float(p) for p in outcome_prices]
    except (TypeError, ValueError):
        return None
    if len(prices) < 1:
        return None

    return NormalizedMarket(
        platform=Platform.POLYMARKET,
        platform_id=str(raw.get("id", "")),
        question=raw.get("question", ""),
        category="",
        implied_prob=prices[0],
        resolved_yes=None,
        closed_at=None,
        volume_usd=float(raw.get("volumeNum", 0) or 0),
        is_resolved=False,
    )


def _parse_ts(val: str | int | float) -> float:
    if isinstance(val, (int, float)):
        return float(val)
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0

"""
Kalshi ingestion worker.
Uses trading-api.kalshi.com/trade-api/v2 with bearer token auth.
"""

import os
import time
import logging
from datetime import datetime, timezone
from typing import Iterator
import requests

from .schema import NormalizedMarket, Platform

logger = logging.getLogger(__name__)

BASE_URL = "https://trading-api.kalshi.com/trade-api/v2"
PAGE_SIZE = 200


def _auth_headers() -> dict:
    token = os.environ.get("KALSHI_API_KEY", "")
    return {"Authorization": f"Bearer {token}", "Accept": "application/json"}


def fetch_resolved_markets(
    min_volume_usd: float = 500.0,
) -> Iterator[NormalizedMarket]:
    """Pull all settled Kalshi markets from Jan 2022 onward."""
    cursor = None

    while True:
        params: dict = {
            "limit": PAGE_SIZE,
            "status": "settled",
        }
        if cursor:
            params["cursor"] = cursor

        try:
            resp = requests.get(
                f"{BASE_URL}/markets",
                headers=_auth_headers(),
                params=params,
                timeout=30,
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Kalshi fetch error: %s", e)
            time.sleep(5)
            continue

        data = resp.json()
        markets = data.get("markets", [])
        if not markets:
            break

        for m in markets:
            try:
                nm = _normalize(m, min_volume_usd)
                if nm is not None:
                    yield nm
            except Exception as e:
                logger.warning("Kalshi normalize error for %s: %s", m.get("ticker"), e)

        cursor = data.get("cursor")
        if not cursor:
            break

        time.sleep(0.3)


def fetch_open_markets() -> Iterator[NormalizedMarket]:
    """Pull active Kalshi markets for fade signal evaluation."""
    cursor = None

    while True:
        params: dict = {"limit": PAGE_SIZE, "status": "open"}
        if cursor:
            params["cursor"] = cursor

        try:
            resp = requests.get(
                f"{BASE_URL}/markets",
                headers=_auth_headers(),
                params=params,
                timeout=30,
            )
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Kalshi open fetch error: %s", e)
            break

        data = resp.json()
        markets = data.get("markets", [])
        if not markets:
            break

        for m in markets:
            try:
                nm = _normalize_open(m)
                if nm is not None:
                    yield nm
            except Exception as e:
                logger.warning("Kalshi open normalize error: %s", e)

        cursor = data.get("cursor")
        if not cursor:
            break

        time.sleep(0.3)


def _normalize(raw: dict, min_volume: float) -> NormalizedMarket | None:
    # Only binary markets with a definitive result
    result = raw.get("result")
    if result not in ("yes", "no"):
        return None

    # Volume filter: volume is in cents on Kalshi
    volume_cents = raw.get("volume", 0) or 0
    volume_usd = float(volume_cents) / 100.0
    if volume_usd < min_volume:
        return None

    # Implied prob: use yes_bid+yes_ask midpoint at close
    yes_bid = raw.get("yes_bid", 0) or 0
    yes_ask = raw.get("yes_ask", 0) or 0
    if yes_bid == 0 and yes_ask == 0:
        # Fall back to last_price
        last_price = raw.get("last_price", 0) or 0
        implied_prob = float(last_price) / 100.0
    else:
        implied_prob = ((float(yes_bid) + float(yes_ask)) / 2.0) / 100.0

    if not (0.0 <= implied_prob <= 1.0):
        return None

    close_time_str = raw.get("close_time") or raw.get("expiration_time")
    if not close_time_str:
        return None

    return NormalizedMarket(
        platform=Platform.KALSHI,
        platform_id=raw.get("ticker", ""),
        question=raw.get("title", ""),
        category="",
        implied_prob=implied_prob,
        resolved_yes=(result == "yes"),
        closed_at=_parse_dt(close_time_str),
        volume_usd=volume_usd,
        is_resolved=True,
    )


def _normalize_open(raw: dict) -> NormalizedMarket | None:
    yes_bid = raw.get("yes_bid", 0) or 0
    yes_ask = raw.get("yes_ask", 0) or 0
    if yes_bid == 0 and yes_ask == 0:
        return None
    implied_prob = ((float(yes_bid) + float(yes_ask)) / 2.0) / 100.0

    return NormalizedMarket(
        platform=Platform.KALSHI,
        platform_id=raw.get("ticker", ""),
        question=raw.get("title", ""),
        category="",
        implied_prob=implied_prob,
        resolved_yes=None,
        closed_at=None,
        volume_usd=float(raw.get("volume", 0) or 0) / 100.0,
        is_resolved=False,
    )


def _parse_dt(val: str) -> datetime:
    return datetime.fromisoformat(val.replace("Z", "+00:00")).replace(tzinfo=timezone.utc)

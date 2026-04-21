"""
Metaculus ingestion worker.
Uses metaculus.com/api2/questions — public read, 100 req/min rate limit.
Continuous questions are binned at 0.5 threshold per spec.
"""

import time
import logging
from datetime import datetime, timezone
from typing import Iterator
import requests

from .schema import NormalizedMarket, Platform

logger = logging.getLogger(__name__)

BASE_URL = "https://www.metaculus.com/api2"
PAGE_SIZE = 100
RATE_LIMIT_SLEEP = 0.65  # ~92 req/min to stay under 100


def fetch_resolved_markets(
    years_back: int = 6,
) -> Iterator[NormalizedMarket]:
    """
    Pull resolved Metaculus binary + continuous questions from 2020 onward.
    Continuous questions binned at 0.5.
    """
    cutoff_year = 2020
    next_url = (
        f"{BASE_URL}/questions/"
        f"?resolved=true&type=binary,continuous"
        f"&limit={PAGE_SIZE}&order_by=-resolve_time"
        f"&publish_time__gte={cutoff_year}-01-01"
    )

    while next_url:
        try:
            resp = requests.get(next_url, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Metaculus fetch error: %s", e)
            time.sleep(10)
            continue

        data = resp.json()
        results = data.get("results", [])

        for q in results:
            try:
                nm = _normalize(q)
                if nm is not None:
                    yield nm
            except Exception as e:
                logger.warning("Metaculus normalize error for %s: %s", q.get("id"), e)

        next_url = data.get("next")
        time.sleep(RATE_LIMIT_SLEEP)


def fetch_open_markets() -> Iterator[NormalizedMarket]:
    """Pull open Metaculus questions for fade signal evaluation."""
    next_url = (
        f"{BASE_URL}/questions/"
        f"?resolved=false&status=open&type=binary"
        f"&limit={PAGE_SIZE}&order_by=-activity"
    )

    while next_url:
        try:
            resp = requests.get(next_url, timeout=30)
            resp.raise_for_status()
        except requests.RequestException as e:
            logger.error("Metaculus open fetch error: %s", e)
            break

        data = resp.json()
        results = data.get("results", [])

        for q in results:
            try:
                nm = _normalize_open(q)
                if nm is not None:
                    yield nm
            except Exception as e:
                logger.warning("Metaculus open normalize error: %s", e)

        next_url = data.get("next")
        time.sleep(RATE_LIMIT_SLEEP)


def _normalize(raw: dict) -> NormalizedMarket | None:
    # Extract community prediction at close
    cp = raw.get("community_prediction") or {}
    pred = cp.get("full", {}).get("q2") if isinstance(cp.get("full"), dict) else None
    if pred is None:
        pred = cp.get("q2")
    if pred is None:
        return None

    implied_prob = float(pred)
    if not (0.0 <= implied_prob <= 1.0):
        return None

    # Resolution
    resolution = raw.get("resolution")
    if resolution is None:
        return None

    # Binary questions: resolution is 1.0=yes, 0.0=no, -1=annulled
    if resolution == -1 or resolution == "-1":
        return None  # exclude annulled

    try:
        res_float = float(resolution)
    except (TypeError, ValueError):
        return None

    # Bin continuous at 0.5
    resolved_yes = res_float >= 0.5

    resolve_time = raw.get("resolve_time") or raw.get("close_time")
    if not resolve_time:
        return None

    # Categories from Metaculus tags
    categories = raw.get("categories", []) or []
    cat_str = ",".join(str(c) for c in categories).lower() if categories else ""

    return NormalizedMarket(
        platform=Platform.METACULUS,
        platform_id=str(raw.get("id", "")),
        question=raw.get("title", ""),
        category=cat_str,  # raw tags; classifier will remap
        implied_prob=implied_prob,
        resolved_yes=resolved_yes,
        closed_at=_parse_dt(resolve_time),
        volume_usd=None,  # Metaculus doesn't have USD volume
        is_resolved=True,
    )


def _normalize_open(raw: dict) -> NormalizedMarket | None:
    cp = raw.get("community_prediction") or {}
    pred = cp.get("full", {}).get("q2") if isinstance(cp.get("full"), dict) else None
    if pred is None:
        pred = cp.get("q2")
    if pred is None:
        return None

    implied_prob = float(pred)
    if not (0.0 <= implied_prob <= 1.0):
        return None

    categories = raw.get("categories", []) or []
    cat_str = ",".join(str(c) for c in categories).lower()

    return NormalizedMarket(
        platform=Platform.METACULUS,
        platform_id=str(raw.get("id", "")),
        question=raw.get("title", ""),
        category=cat_str,
        implied_prob=implied_prob,
        resolved_yes=None,
        closed_at=None,
        volume_usd=None,
        is_resolved=False,
    )


def _parse_dt(val: str) -> datetime:
    return datetime.fromisoformat(val.replace("Z", "+00:00")).replace(tzinfo=timezone.utc)

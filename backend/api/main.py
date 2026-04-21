"""
Calibration Score — FastAPI REST layer.
All 7 endpoints per spec, plus OpenAPI docs at /docs.
"""

from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from typing import Any, Optional

import asyncpg
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(
    title="Calibration Score API",
    description="Cross-platform prediction market calibration audit system",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://calibration:calibration@localhost:5432/calibration"
)

_pool: Optional[asyncpg.Pool] = None


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=10)
    return _pool


@app.on_event("startup")
async def startup():
    await get_pool()


@app.on_event("shutdown")
async def shutdown():
    if _pool:
        await _pool.close()


# ─── Response Models ────────────────────────────────────────────────────────

class BinResponse(BaseModel):
    bin_lower: float
    bin_upper: float
    avg_prob: float
    resolution_rate: Optional[float]
    n: int


class CalibrationResponse(BaseModel):
    platform: str
    category: str
    n_markets: int
    brier_score: Optional[float]
    ece: Optional[float]
    mce: Optional[float]
    overconfidence_index: Optional[float]
    trailing_12m_brier: Optional[float]
    trailing_12m_ece: Optional[float]
    bins: list[BinResponse]


class BrierRankRow(BaseModel):
    platform: str
    category: str
    brier_score: float
    n_markets: int
    ece: float


class FadeSignalResponse(BaseModel):
    platform: str
    platform_id: str
    question: str
    category: str
    implied_prob: float
    historical_resolution_rate: float
    fade_delta: float
    fade_confidence: float
    fade_score: float
    n_comparables: int
    direction: str


class FadeResponse(BaseModel):
    generated_at: str
    signals: list[FadeSignalResponse]


class MarketRow(BaseModel):
    id: str
    platform: str
    platform_id: str
    question: str
    category: str
    implied_prob: float
    resolved_yes: bool
    closed_at: str
    volume_usd: Optional[float]


class PaginatedMarkets(BaseModel):
    total: int
    page: int
    page_size: int
    markets: list[MarketRow]


# ─── Helpers ────────────────────────────────────────────────────────────────

def _nan_to_none(v: Any) -> Any:
    if isinstance(v, float) and math.isnan(v):
        return None
    return v


def _row_to_cal(row: asyncpg.Record) -> CalibrationResponse:
    import json
    bins_raw = json.loads(row["bins_json"]) if row["bins_json"] else []
    bins = [
        BinResponse(
            bin_lower=b["bin_lower"],
            bin_upper=b["bin_upper"],
            avg_prob=b["avg_prob"],
            resolution_rate=_nan_to_none(b.get("resolution_rate")),
            n=b["n"],
        )
        for b in bins_raw
    ]
    return CalibrationResponse(
        platform=row["platform"],
        category=row["category"],
        n_markets=row["n_markets"],
        brier_score=_nan_to_none(row["brier_score"]),
        ece=_nan_to_none(row["ece"]),
        mce=_nan_to_none(row["mce"]),
        overconfidence_index=_nan_to_none(row["overconfidence_index"]),
        trailing_12m_brier=_nan_to_none(row["trailing_12m_brier"]),
        trailing_12m_ece=_nan_to_none(row["trailing_12m_ece"]),
        bins=bins,
    )


# ─── Endpoints ───────────────────────────────────────────────────────────────

@app.get("/calibration", response_model=list[CalibrationResponse], tags=["Calibration"])
async def get_all_calibration():
    """Full calibration curves for all platforms and categories."""
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM calibration_scores ORDER BY platform, category"
    )
    return [_row_to_cal(r) for r in rows]


@app.get("/calibration/{platform}", response_model=list[CalibrationResponse], tags=["Calibration"])
async def get_platform_calibration(platform: str):
    """Calibration data for a single platform."""
    pool = await get_pool()
    rows = await pool.fetch(
        "SELECT * FROM calibration_scores WHERE platform = $1 ORDER BY category",
        platform,
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"No calibration data for platform '{platform}'")
    return [_row_to_cal(r) for r in rows]


@app.get("/calibration/{platform}/{category}", response_model=CalibrationResponse, tags=["Calibration"])
async def get_platform_category_calibration(platform: str, category: str):
    """Single platform-category calibration curve."""
    pool = await get_pool()
    row = await pool.fetchrow(
        "SELECT * FROM calibration_scores WHERE platform = $1 AND category = $2",
        platform, category,
    )
    if not row:
        raise HTTPException(
            status_code=404,
            detail=f"No calibration data for {platform}/{category}"
        )
    return _row_to_cal(row)


@app.get("/brier", response_model=list[BrierRankRow], tags=["Scoring"])
async def get_brier_scores():
    """Brier scores ranked by platform and category (ascending = better)."""
    pool = await get_pool()
    rows = await pool.fetch(
        """
        SELECT platform, category, brier_score, n_markets, ece
        FROM calibration_scores
        WHERE brier_score IS NOT NULL
        ORDER BY brier_score ASC
        """
    )
    return [
        BrierRankRow(
            platform=r["platform"],
            category=r["category"],
            brier_score=r["brier_score"],
            n_markets=r["n_markets"],
            ece=r["ece"] or 0.0,
        )
        for r in rows
    ]


@app.get("/fade", response_model=FadeResponse, tags=["Fade Signals"])
async def get_fade_signals(
    min_score: float = Query(0.05, description="Minimum absolute fade score to include"),
    platform: Optional[str] = Query(None, description="Filter by platform"),
    category: Optional[str] = Query(None, description="Filter by category"),
    limit: int = Query(100, le=500),
):
    """All open markets with fade score above threshold."""
    pool = await get_pool()

    conditions = ["ABS(fade_score) >= $1"]
    params: list[Any] = [min_score]

    if platform:
        params.append(platform)
        conditions.append(f"platform = ${len(params)}")
    if category:
        params.append(category)
        conditions.append(f"category = ${len(params)}")

    params.append(limit)
    where = " AND ".join(conditions)

    rows = await pool.fetch(
        f"""
        SELECT platform, platform_id, question, category,
               implied_prob, historical_resolution_rate,
               fade_delta, fade_confidence, fade_score,
               n_comparables, direction
        FROM fade_signals
        WHERE {where}
        ORDER BY ABS(fade_score) DESC
        LIMIT ${len(params)}
        """,
        *params,
    )

    signals = [
        FadeSignalResponse(
            platform=r["platform"],
            platform_id=r["platform_id"],
            question=r["question"],
            category=r["category"],
            implied_prob=r["implied_prob"],
            historical_resolution_rate=r["historical_resolution_rate"],
            fade_delta=r["fade_delta"],
            fade_confidence=r["fade_confidence"],
            fade_score=r["fade_score"],
            n_comparables=r["n_comparables"],
            direction=r["direction"],
        )
        for r in rows
    ]

    return FadeResponse(
        generated_at=datetime.now(timezone.utc).isoformat(),
        signals=signals,
    )


@app.get("/fade/{platform}", response_model=FadeResponse, tags=["Fade Signals"])
async def get_platform_fade_signals(
    platform: str,
    min_score: float = Query(0.05),
    limit: int = Query(100, le=500),
):
    """Fade signals for a single platform."""
    pool = await get_pool()
    rows = await pool.fetch(
        """
        SELECT platform, platform_id, question, category,
               implied_prob, historical_resolution_rate,
               fade_delta, fade_confidence, fade_score,
               n_comparables, direction
        FROM fade_signals
        WHERE platform = $1 AND ABS(fade_score) >= $2
        ORDER BY ABS(fade_score) DESC
        LIMIT $3
        """,
        platform, min_score, limit,
    )

    signals = [
        FadeSignalResponse(**dict(r))
        for r in rows
    ]
    return FadeResponse(
        generated_at=datetime.now(timezone.utc).isoformat(),
        signals=signals,
    )


@app.get("/markets/resolved", response_model=PaginatedMarkets, tags=["Markets"])
async def get_resolved_markets(
    platform: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    resolved_yes: Optional[bool] = Query(None),
    min_prob: Optional[float] = Query(None, ge=0.0, le=1.0),
    max_prob: Optional[float] = Query(None, ge=0.0, le=1.0),
    after: Optional[str] = Query(None, description="ISO datetime filter on closed_at"),
    before: Optional[str] = Query(None, description="ISO datetime filter on closed_at"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, le=200),
):
    """Paginated resolved market history with filters."""
    pool = await get_pool()

    conditions = ["1=1"]
    params: list[Any] = []

    def add(cond: str, val: Any):
        params.append(val)
        conditions.append(f"{cond} ${len(params)}")

    if platform:
        add("platform =", platform)
    if category:
        add("category =", category)
    if resolved_yes is not None:
        add("resolved_yes =", resolved_yes)
    if min_prob is not None:
        add("implied_prob >=", min_prob)
    if max_prob is not None:
        add("implied_prob <=", max_prob)
    if after:
        add("closed_at >=", after)
    if before:
        add("closed_at <=", before)

    where = " AND ".join(conditions)
    offset = (page - 1) * page_size

    count_row = await pool.fetchrow(
        f"SELECT COUNT(*) FROM resolved_markets WHERE {where}", *params
    )
    total = count_row["count"]

    params_with_pagination = params + [page_size, offset]
    rows = await pool.fetch(
        f"""
        SELECT id::text, platform, platform_id, question, category,
               implied_prob, resolved_yes,
               closed_at::text as closed_at, volume_usd
        FROM resolved_markets
        WHERE {where}
        ORDER BY closed_at DESC
        LIMIT ${len(params_with_pagination) - 1}
        OFFSET ${len(params_with_pagination)}
        """,
        *params_with_pagination,
    )

    return PaginatedMarkets(
        total=total,
        page=page,
        page_size=page_size,
        markets=[MarketRow(**dict(r)) for r in rows],
    )


@app.get("/health", tags=["System"])
async def health():
    return {"status": "ok", "ts": datetime.now(timezone.utc).isoformat()}

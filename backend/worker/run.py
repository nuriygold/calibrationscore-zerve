"""
Background worker — orchestrates the full pipeline:
1. Ingest resolved markets from all three platforms
2. Classify categories
3. Persist to PostgreSQL
4. Compute calibration scores
5. Fetch open markets + generate fade signals
6. Persist scores and signals

Runs on startup then loops every 10 minutes for open market updates,
and nightly for resolved market refresh.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime, timezone

import asyncpg

from ingestion import polymarket, kalshi, metaculus, classify, NormalizedMarket, Platform
from scoring import compute_all_calibrations, generate_fade_signals, FadeSignal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://calibration:calibration@localhost:5432/calibration"
)

OPEN_MARKET_REFRESH_S = 10 * 60   # 10 minutes
RESOLVED_REFRESH_S = 24 * 3600    # nightly


async def upsert_resolved_market(conn: asyncpg.Connection, m: NormalizedMarket):
    await conn.execute(
        """
        INSERT INTO resolved_markets
            (platform, platform_id, question, category, implied_prob, resolved_yes, closed_at, volume_usd)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
        ON CONFLICT (platform, platform_id) DO NOTHING
        """,
        m.platform.value, m.platform_id, m.question, m.category,
        m.implied_prob, m.resolved_yes, m.closed_at, m.volume_usd,
    )


async def ingest_resolved(pool: asyncpg.Pool):
    logger.info("Starting resolved market ingestion...")
    count = 0

    async with pool.acquire() as conn:
        for source, fetcher in [
            (Platform.POLYMARKET, polymarket.fetch_resolved_markets),
            (Platform.KALSHI, kalshi.fetch_resolved_markets),
            (Platform.METACULUS, metaculus.fetch_resolved_markets),
        ]:
            logger.info("Ingesting resolved from %s...", source.value)
            for market in fetcher():
                market.category = classify(market.question, market.category).value
                if market.is_valid_for_calibration():
                    await upsert_resolved_market(conn, market)
                    count += 1
                    if count % 500 == 0:
                        logger.info("Ingested %d markets so far...", count)

    logger.info("Resolved ingestion complete: %d total", count)


async def compute_and_store_calibration(pool: asyncpg.Pool):
    logger.info("Computing calibration scores...")

    async with pool.acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT platform, category, implied_prob, resolved_yes,
                   EXTRACT(EPOCH FROM closed_at) as closed_at_ts
            FROM resolved_markets
            ORDER BY platform, category
            """
        )

    markets = [dict(r) for r in rows]
    results = compute_all_calibrations(markets)

    async with pool.acquire() as conn:
        for r in results:
            bins_json = json.dumps([
                {
                    "bin_lower": b.bin_lower,
                    "bin_upper": b.bin_upper,
                    "avg_prob": b.avg_prob,
                    "resolution_rate": b.resolution_rate,
                    "n": b.n,
                }
                for b in r.bins
            ])
            await conn.execute(
                """
                INSERT INTO calibration_scores
                    (platform, category, n_markets, brier_score, ece, mce,
                     overconfidence_index, trailing_12m_brier, trailing_12m_ece,
                     bins_json, computed_at)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)
                ON CONFLICT (platform, category) DO UPDATE SET
                    n_markets = EXCLUDED.n_markets,
                    brier_score = EXCLUDED.brier_score,
                    ece = EXCLUDED.ece,
                    mce = EXCLUDED.mce,
                    overconfidence_index = EXCLUDED.overconfidence_index,
                    trailing_12m_brier = EXCLUDED.trailing_12m_brier,
                    trailing_12m_ece = EXCLUDED.trailing_12m_ece,
                    bins_json = EXCLUDED.bins_json,
                    computed_at = EXCLUDED.computed_at
                """,
                r.platform, r.category, r.n_markets,
                r.brier_score, r.ece, r.mce, r.overconfidence_index,
                r.trailing_12m_brier, r.trailing_12m_ece,
                bins_json, datetime.now(timezone.utc),
            )

    logger.info("Stored %d calibration results", len(results))
    return results


async def refresh_fade_signals(pool: asyncpg.Pool, calibration_results):
    logger.info("Refreshing fade signals...")

    open_markets = []
    for source, fetcher in [
        (Platform.POLYMARKET, polymarket.fetch_open_markets),
        (Platform.KALSHI, kalshi.fetch_open_markets),
        (Platform.METACULUS, metaculus.fetch_open_markets),
    ]:
        for market in fetcher():
            market.category = classify(market.question, market.category).value
            open_markets.append({
                "platform": market.platform.value,
                "platform_id": market.platform_id,
                "question": market.question,
                "category": market.category,
                "implied_prob": market.implied_prob,
            })

    logger.info("Fetched %d open markets", len(open_markets))

    signals = generate_fade_signals(open_markets, calibration_results)
    logger.info("Generated %d fade signals", len(signals))

    async with pool.acquire() as conn:
        # Clear stale signals
        await conn.execute("DELETE FROM fade_signals")
        for s in signals:
            await conn.execute(
                """
                INSERT INTO fade_signals
                    (platform, platform_id, question, category, implied_prob,
                     historical_resolution_rate, fade_delta, fade_confidence,
                     fade_score, n_comparables, direction, generated_at)
                VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12)
                ON CONFLICT (platform, platform_id) DO UPDATE SET
                    implied_prob = EXCLUDED.implied_prob,
                    historical_resolution_rate = EXCLUDED.historical_resolution_rate,
                    fade_delta = EXCLUDED.fade_delta,
                    fade_confidence = EXCLUDED.fade_confidence,
                    fade_score = EXCLUDED.fade_score,
                    n_comparables = EXCLUDED.n_comparables,
                    direction = EXCLUDED.direction,
                    generated_at = EXCLUDED.generated_at
                """,
                s.platform, s.platform_id, s.question, s.category,
                s.implied_prob, s.historical_resolution_rate,
                s.fade_delta, s.fade_confidence, s.fade_score,
                s.n_comparables, s.direction,
                datetime.now(timezone.utc),
            )


async def main():
    pool = await asyncpg.create_pool(DATABASE_URL, min_size=2, max_size=5)
    logger.info("Worker connected to database")

    last_resolved_refresh = 0.0

    while True:
        now = time.time()

        # Full resolved refresh nightly (or on first run)
        if now - last_resolved_refresh > RESOLVED_REFRESH_S:
            try:
                await ingest_resolved(pool)
                calibration_results = await compute_and_store_calibration(pool)
                last_resolved_refresh = time.time()
            except Exception as e:
                logger.error("Resolved ingestion error: %s", e, exc_info=True)
                calibration_results = []
        else:
            # Load existing calibration from DB for fade signal generation
            async with pool.acquire() as conn:
                rows = await conn.fetch("SELECT * FROM calibration_scores")
            from scoring.calibration import CalibrationResult, BinStats
            import json as _json
            calibration_results = []
            for row in rows:
                bins = [BinStats(**b) for b in _json.loads(row["bins_json"] or "[]")]
                calibration_results.append(CalibrationResult(
                    platform=row["platform"],
                    category=row["category"],
                    n_markets=row["n_markets"],
                    brier_score=row["brier_score"],
                    ece=row["ece"],
                    mce=row["mce"],
                    overconfidence_index=row["overconfidence_index"],
                    trailing_12m_brier=row["trailing_12m_brier"],
                    trailing_12m_ece=row["trailing_12m_ece"],
                    bins=bins,
                ))

        # Open market fade signals every 10 minutes
        try:
            await refresh_fade_signals(pool, calibration_results)
        except Exception as e:
            logger.error("Fade signal error: %s", e, exc_info=True)

        logger.info("Worker cycle complete. Sleeping %ds...", OPEN_MARKET_REFRESH_S)
        await asyncio.sleep(OPEN_MARKET_REFRESH_S)


if __name__ == "__main__":
    asyncio.run(main())

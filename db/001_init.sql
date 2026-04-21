-- Calibration Score — PostgreSQL schema
-- Run after TimescaleDB extension is enabled

CREATE EXTENSION IF NOT EXISTS timescaledb;
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── Resolved Markets ────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS resolved_markets (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    platform     TEXT NOT NULL,        -- polymarket | kalshi | metaculus
    platform_id  TEXT NOT NULL,
    question     TEXT NOT NULL,
    category     TEXT NOT NULL,        -- politics | macro | crypto | sports | ai | geopolitics | other
    implied_prob FLOAT NOT NULL,       -- probability at market close, 0..1
    resolved_yes BOOLEAN NOT NULL,
    closed_at    TIMESTAMPTZ NOT NULL,
    volume_usd   FLOAT,
    created_at   TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (platform, platform_id)
);

CREATE INDEX IF NOT EXISTS idx_rm_platform_category ON resolved_markets (platform, category);
CREATE INDEX IF NOT EXISTS idx_rm_closed_at ON resolved_markets (closed_at DESC);
CREATE INDEX IF NOT EXISTS idx_rm_implied_prob ON resolved_markets (implied_prob);

-- ─── Odds History (TimescaleDB hypertable) ────────────────────────────────────

CREATE TABLE IF NOT EXISTS odds_history (
    platform    TEXT NOT NULL,
    platform_id TEXT NOT NULL,
    implied_prob FLOAT NOT NULL,
    sampled_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

SELECT create_hypertable('odds_history', 'sampled_at', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_oh_platform_id ON odds_history (platform, platform_id, sampled_at DESC);

-- ─── Calibration Scores ───────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS calibration_scores (
    platform              TEXT NOT NULL,
    category              TEXT NOT NULL,
    n_markets             INT NOT NULL,
    brier_score           FLOAT,
    ece                   FLOAT,    -- Expected Calibration Error
    mce                   FLOAT,    -- Maximum Calibration Error
    overconfidence_index  FLOAT,    -- signed avg deviation 70-90% range
    trailing_12m_brier    FLOAT,
    trailing_12m_ece      FLOAT,
    bins_json             TEXT,     -- JSON array of BinStats
    computed_at           TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (platform, category)
);

-- ─── Fade Signals ─────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS fade_signals (
    platform                    TEXT NOT NULL,
    platform_id                 TEXT NOT NULL,
    question                    TEXT NOT NULL,
    category                    TEXT NOT NULL,
    implied_prob                FLOAT NOT NULL,
    historical_resolution_rate  FLOAT NOT NULL,
    fade_delta                  FLOAT NOT NULL,
    fade_confidence             FLOAT NOT NULL,
    fade_score                  FLOAT NOT NULL,
    n_comparables               INT NOT NULL,
    direction                   TEXT NOT NULL,   -- overpriced | underpriced
    generated_at                TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (platform, platform_id)
);

CREATE INDEX IF NOT EXISTS idx_fs_fade_score ON fade_signals (ABS(fade_score) DESC);
CREATE INDEX IF NOT EXISTS idx_fs_platform ON fade_signals (platform);
CREATE INDEX IF NOT EXISTS idx_fs_category ON fade_signals (category);

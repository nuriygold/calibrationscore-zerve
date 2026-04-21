# Calibration Score

**Cross-platform prediction market calibration audit system.**

ZerveHack 2026 submission by Nuriy.

Built with: Polymarket API · Kalshi API · Metaculus API · Python · pandas · scikit-learn · FastAPI · PostgreSQL + TimescaleDB · React 18 · Plotly · Recharts

---

## The Problem

Prediction markets aren't uniformly well-calibrated. Calibration varies by category (politics vs. macro vs. AI), by platform, and over time. Currently there's no cross-platform system that makes those patterns measurable, visible, and tradeable.

## What We Built

A live audit pipeline that:
- Pulls resolved and open market data from Polymarket, Kalshi, and Metaculus
- Normalizes structurally different API formats into a single schema
- Computes calibration curves, Brier scores, ECE, and MCE per platform-category pair
- Surfaces a live **fade signal** — open markets where historical calibration patterns suggest systematic mispricing
- Exposes everything via a REST API and interactive React dashboard

---

## Architecture

```
Polymarket API  ──┐
Kalshi API      ──┼── Normalization Layer ── PostgreSQL/TimescaleDB
Metaculus API   ──┘         │
                            ├── Calibration Scorer ── /calibration endpoints
                            └── Fade Signal Engine ── /fade endpoints
                                                          │
                                               React Dashboard (live)
```

### Stack

| Layer | Technology |
|-------|-----------|
| Orchestration | Docker Compose |
| Ingestion | Python 3.11 |
| Scoring | pandas, scikit-learn, numpy |
| API | FastAPI + asyncpg |
| Primary DB | PostgreSQL 15 |
| Time-series | TimescaleDB |
| Frontend | React 18 + Vite |
| Charts | Recharts + Plotly |
| Styling | Tailwind CSS |

---

## Quick Start

### Prerequisites
- Docker + Docker Compose
- Kalshi API key (free at kalshi.com — Polymarket and Metaculus are public)

### Run

```bash
# Clone and enter
git clone <repo>
cd calibration-score

# Set your Kalshi key (optional — skips Kalshi if absent)
export KALSHI_API_KEY=your_key_here

# Start everything
docker compose up --build

# API: http://localhost:8000
# Dashboard: http://localhost:5173
# API docs: http://localhost:8000/docs
```

The worker begins ingesting resolved markets on startup (~5-15 min for first full load depending on API rate limits). Fade signals populate once the first calibration run completes.

---

## API Reference

| Endpoint | Description |
|----------|-------------|
| `GET /calibration` | All platform-category calibration curves |
| `GET /calibration/{platform}` | Single platform |
| `GET /calibration/{platform}/{category}` | Single platform-category curve |
| `GET /brier` | Brier scores ranked (lower = better calibrated) |
| `GET /fade?min_score=0.05` | Open markets with fade score above threshold |
| `GET /fade/{platform}` | Fade signals for one platform |
| `GET /markets/resolved` | Paginated resolved market history |

Full OpenAPI docs at `/docs`.

### Sample Fade Signal Response

```json
{
  "generated_at": "2026-04-20T15:00:00Z",
  "signals": [{
    "platform": "polymarket",
    "question": "Fed cuts rates before July 2026?",
    "category": "macro",
    "implied_prob": 0.74,
    "historical_resolution_rate": 0.61,
    "fade_delta": -0.13,
    "fade_confidence": 0.82,
    "fade_score": -0.107,
    "n_comparables": 82,
    "direction": "overpriced"
  }]
}
```

---

## Calibration Methodology

**Calibration** measures whether stated probabilities match empirical outcomes.
A perfectly calibrated market sees 70% probability events resolve positively 70% of the time.

We compute per platform-category pair:
- **Calibration curves**: bins resolved markets by implied probability at close into deciles, plots empirical resolution rate vs. stated probability
- **Brier Score**: mean squared error between forecast and outcome
- **ECE** (Expected Calibration Error): weighted average absolute deviation from perfect calibration
- **MCE** (Maximum Calibration Error): worst single bin deviation
- **Overconfidence Index**: signed average deviation in the 70-90% probability range

**Fade Signal**: For each open market, we find the historical calibration bin matching its current implied probability and compute:
```
fade_delta = historical_resolution_rate(bin) - current_implied_prob
fade_confidence = min(n_comparables / 100, 1.0)
fade_score = fade_delta * fade_confidence
```
Markets where |fade_score| > 0.10 with 30+ historical comparables get flagged.

---

## Data Sources

| Platform | Auth | Scope |
|----------|------|-------|
| Polymarket | Public read | All markets resolved in past 24 months, volume > $500 |
| Kalshi | Bearer token | All settled markets since Jan 2022, volume > $500 |
| Metaculus | Public read (100 req/min) | Binary + continuous questions since 2020 |

**Category taxonomy**: politics · macro · crypto · sports · ai · geopolitics · other — classified by keyword matcher (~91% agreement with manual review on 500-market holdout).

---

## Known Limitations

- Metaculus community forecasts aggregate many forecasters and may not be comparable to single-market-maker platforms
- Category classifier is keyword-based and can misclassify edge cases
- Fade signal engine assumes future calibration matches historical patterns — structural platform changes can invalidate this
- Volume weighting not implemented: a $50k market and a $500 market count equally within a bin

---

## License

MIT

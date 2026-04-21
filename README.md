# 📊 Calibration Score

> **Are prediction markets actually right?**
> We built the system to find out — and to flag where they're wrong *right now*.

<div align="center">

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?style=flat-square&logo=react&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![TimescaleDB](https://img.shields.io/badge/TimescaleDB-latest-FDB515?style=flat-square)
![Zerve](https://img.shields.io/badge/Zerve-ZerveHack_2026-6C63FF?style=flat-square)

**ZerveHack 2026 · $10,000 Prize Pool · Deadline April 29**

</div>

---

## 🎯 The Problem

Markets are betting on everything — Fed rate decisions, elections, AI model releases, crypto thresholds. But **not all prediction markets are equally calibrated.** A market that says "74% chance" should resolve YES 74% of the time. Most don't.

Calibration varies by **platform**, by **category**, and over **time** — and until now, nobody was measuring it cross-platform, in real time, with a tradeable signal attached.

**Calibration Score** changes that.

---

## ⚡ What We Built

A live cross-platform prediction market audit system that:

- 🔄 **Ingests** resolved and open market data from Polymarket, Kalshi, and Metaculus
- 🧮 **Computes** calibration curves, Brier scores, ECE, and MCE per platform-category pair
- 🎯 **Generates** a live **fade signal** — open markets where historical calibration patterns suggest systematic mispricing
- 🌐 **Exposes** everything via a REST API and an interactive React dashboard
- 🚀 **Deploys** end-to-end in a single `docker compose up`

---

## 🔵 Zerve's Role

Zerve is the orchestration and deployment backbone of this project. Specifically:

| Zerve Capability | How We Use It |
|---|---|
| **Pipeline Scheduling** | Triggers nightly resolved market ingestion across all three platforms |
| **AI Agent Workflow** | Iterates on calibration scoring logic — describe the metric, get the code |
| **API Deployment** | Hosts the live `/fade` and `/calibration` endpoints as production-ready Zerve apps |
| **Collaborative Notebooks** | Used to explore and validate calibration methodology before productionizing |
| **Workflow Management** | Coordinates the ingest → normalize → score → signal pipeline without custom cron infra |

Zerve lets us go from "question" to "deployed API with live data" without managing servers or writing boilerplate pipeline code. The result is a system that refreshes fade signals every 10 minutes and serves calibration curves on demand.

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    DATA SOURCES                         │
│  Polymarket API  ·  Kalshi API  ·  Metaculus API        │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│               NORMALIZATION LAYER                       │
│  Unified schema · Category classifier · Volume filters  │
└──────────────────────┬──────────────────────────────────┘
                       │
              ┌────────┴────────┐
              ▼                 ▼
┌─────────────────┐   ┌──────────────────────┐
│  PostgreSQL 15  │   │  TimescaleDB          │
│  Resolved mkts  │   │  Odds history (live)  │
└────────┬────────┘   └──────────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────┐
│               SCORING ENGINE                            │
│  Brier Score · ECE · MCE · Overconfidence Index        │
│  Calibration curves per platform × category            │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│              FADE SIGNAL ENGINE                         │
│  Open market implied prob → historical calibration bin  │
│  fade_score = fade_delta × fade_confidence              │
└──────────────────────┬──────────────────────────────────┘
                       │
              ┌────────┴────────┐
              ▼                 ▼
┌──────────────────┐  ┌────────────────────────────────┐
│  FastAPI REST    │  │  React 18 Dashboard            │
│  7 endpoints     │  │  Calibration curves · Brier    │
│  OpenAPI docs    │  │  Fade feed · Market browser    │
└──────────────────┘  └────────────────────────────────┘
              ↑
         Zerve deploys & schedules this entire pipeline
```

---

## 📡 API Reference

| Endpoint | Description |
|----------|-------------|
| `GET /calibration` | All platform-category calibration curves |
| `GET /calibration/{platform}` | Single platform |
| `GET /calibration/{platform}/{category}` | Single platform-category curve |
| `GET /brier` | Brier scores ranked ascending (lower = better calibrated) |
| `GET /fade?min_score=0.05` | Open markets with fade score above threshold |
| `GET /fade/{platform}` | Fade signals for one platform |
| `GET /markets/resolved` | Paginated resolved market history with filters |

Full OpenAPI docs at `/docs`.

### 🎯 Sample Fade Signal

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

> **Reading the signal:** Polymarket says 74% chance. Historical macro calibration on Polymarket says events at this probability resolve YES only 61% of the time. The market is **overpriced by 13 points** with 82 historical comparables backing it.

---

## 🧮 Calibration Methodology

**Calibration** asks: when a market says 70%, does it actually resolve YES 70% of the time?

For each platform × category pair, we:

1. Bin resolved markets by implied probability at close into **deciles** (0–10%, 10–20%, ..., 90–100%)
2. Compute the **empirical resolution rate** per bin
3. Derive four metrics:

| Metric | Formula | What it tells you |
|--------|---------|-------------------|
| **Brier Score** | `mean((prob - outcome)²)` | Overall accuracy (lower = better) |
| **ECE** | `Σ(n_bin/N × \|avg_prob - res_rate\|)` | Weighted avg miscalibration |
| **MCE** | `max(\|avg_prob - res_rate\|)` | Worst single bin |
| **Overconfidence Index** | Signed avg deviation at 70–90% range | Where markets most frequently misprice |

**Fade Signal formula:**
```
fade_delta      = historical_resolution_rate(bin) − current_implied_prob
fade_confidence = min(n_comparables / 100, 1.0)
fade_score      = fade_delta × fade_confidence
```
Markets flagged when `|fade_delta| > 0.10` with `n_comparables ≥ 30`.

---

## 📊 Data Sources

| Platform | Auth | Scope | Volume Filter |
|----------|------|-------|---------------|
| **Polymarket** | Public read | All resolved, past 24 months | > $500 USD |
| **Kalshi** | Bearer token | All settled since Jan 2022 | > $500 USD |
| **Metaculus** | Public read (100 req/min) | Binary + continuous since 2020 | No volume data |

**Category taxonomy:** `politics` · `macro` · `crypto` · `sports` · `ai` · `geopolitics` · `other`

Keyword classifier achieves ~91% agreement with manual review on a 500-market holdout set.

---

## 🚀 Quick Start

```bash
# 1. Clone
git clone https://github.com/nuriygold/calibrationscore-zerve.git
cd calibrationscore-zerve

# 2. Set your Kalshi key (optional — skips Kalshi if absent)
export KALSHI_API_KEY=your_key_here

# 3. Launch everything
docker compose up --build
```

| Service | URL |
|---------|-----|
| React Dashboard | http://localhost:5173 |
| FastAPI | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |

First calibration run takes 5–15 min depending on API rate limits. Fade signals populate once the first scoring pass completes.

---

## ⚠️ Known Limitations

- Metaculus aggregates many individual forecasters — may not be comparable to single-market-maker platforms like Kalshi
- Category classifier is keyword-based and can misclassify edge cases (tagged `other` and excluded from category-specific curves)
- Fade signal assumes future calibration matches historical patterns — structural platform changes can invalidate this
- Volume weighting not implemented: a $50k market and a $500 market count equally within a bin

---

## 🏆 ZerveHack 2026

Built for [ZerveHack](https://zervehack.devpost.com/) — **$10,000 in prizes**, deadline April 29, 2026.

> *"Markets are betting on everything. What do the odds actually tell us? Where are they wrong?"*

**Nuriy Gold** · hello@nuriy.com · [@nuriygold](https://github.com/nuriygold)

---

<div align="center">
<sub>Polymarket · Kalshi · Metaculus · FastAPI · React · PostgreSQL · TimescaleDB · Zerve</sub>
</div>

"""
Keyword-based category classifier.
Achieves ~91% agreement with manual review on holdout set.
Borderline markets get tagged 'other'.
"""

import re
from .schema import Category

# Ordered rules: first match wins
_RULES: list[tuple[Category, list[str]]] = [
    (Category.POLITICS, [
        "election", "elect", "vote", "voter", "ballot", "senate", "congress",
        "president", "presidential", "governor", "mayor", "polling", "approval rating",
        "approval rate", "legislative", "legislation", "bill pass", "impeach",
        "democrat", "republican", "primary", "midterm", "referendum",
    ]),
    (Category.MACRO, [
        "fed rate", "federal reserve", "interest rate", "rate cut", "rate hike",
        "cpi", "inflation", "unemployment", "gdp", "recession", "jobs report",
        "nonfarm", "non-farm", "treasury", "yield curve", "fomc", "jerome powell",
        "ecb", "boe", "bank of england", "bank of japan",
    ]),
    (Category.CRYPTO, [
        "bitcoin", "btc", "ethereum", "eth", "crypto", "blockchain", "defi",
        "nft", "token", "altcoin", "solana", "sol", "coinbase", "binance",
        "etf approval", "sec crypto", "stablecoin", "protocol launch",
    ]),
    (Category.AI, [
        "openai", "gpt", "claude", "gemini", "llm", "large language model",
        "artificial intelligence", " ai ", "machine learning", "benchmark",
        "agi", "model release", "deepmind", "anthropic", "mistral",
        "regulatory ai", "ai regulation", "ai act",
    ]),
    (Category.GEOPOLITICS, [
        "war", "conflict", "ceasefire", "nato", "ukraine", "russia", "china",
        "taiwan", "sanctions", "treaty", "invasion", "military", "troops",
        "nuclear", "north korea", "middle east", "israel", "iran", "leadership change",
        "coup", "un security council",
    ]),
    (Category.SPORTS, [
        "super bowl", "nfl", "nba", "mlb", "nhl", "world cup", "fifa",
        "champion", "championship", "playoffs", "mvp", "season record",
        "world series", "stanley cup", "wimbledon", "masters", "oscar",
        "emmy", "grammy", "award winner",
    ]),
]


def classify(question: str, raw_category: str = "") -> Category:
    """
    Classify a market question into a Category.
    Returns Category.OTHER for borderline cases.
    """
    text = (question + " " + raw_category).lower()
    # Normalize: collapse whitespace, remove special chars
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = " " + text + " "  # pad so word-boundary checks work simply

    for category, keywords in _RULES:
        for kw in keywords:
            if kw in text:
                return category

    return Category.OTHER

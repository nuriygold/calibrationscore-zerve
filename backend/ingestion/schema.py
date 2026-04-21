"""
Unified market schema shared across all platform ingestion workers.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import uuid


class Platform(str, Enum):
    POLYMARKET = "polymarket"
    KALSHI = "kalshi"
    METACULUS = "metaculus"


class Category(str, Enum):
    POLITICS = "politics"
    MACRO = "macro"
    CRYPTO = "crypto"
    SPORTS = "sports"
    AI = "ai"
    GEOPOLITICS = "geopolitics"
    OTHER = "other"


@dataclass
class NormalizedMarket:
    platform: Platform
    platform_id: str
    question: str
    category: str  # Category enum value, filled by classifier
    implied_prob: float          # probability at market close (0..1)
    resolved_yes: Optional[bool] # None for open markets
    closed_at: Optional[datetime]
    volume_usd: Optional[float]
    is_resolved: bool
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def is_valid_for_calibration(self) -> bool:
        """Check if this market can be used in calibration scoring."""
        return (
            self.is_resolved
            and self.resolved_yes is not None
            and self.implied_prob is not None
            and 0.0 <= self.implied_prob <= 1.0
            and self.closed_at is not None
        )

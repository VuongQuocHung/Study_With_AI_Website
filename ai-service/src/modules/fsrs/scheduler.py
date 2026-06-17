"""FSRS v4 Scheduler — Free Spaced Repetition Scheduler.

Based on the open-source FSRS algorithm by Jarrett Ye.
Reference: https://github.com/open-spaced-repetition/fsrs4anki
"""

import math
from datetime import datetime, timedelta
from typing import Tuple

from src.core.config import settings
from src.modules.fsrs.models import Card, CardState, ReviewLog

# ── FSRS v4 Default Parameters ──
DEFAULT_WEIGHTS = [
    0.4, 0.6, 2.4, 5.8,    # w0-w3: initial stability for each rating
    4.93, 0.94, 0.86, 0.01, # w4-w7: difficulty params
    1.49, 0.14, 0.94,       # w8-w10: stability params
    2.18, 0.05, 0.34, 1.26, # w11-w14: recall params
    0.29, 2.61,             # w15-w16: additional params
]


class FSRSScheduler:
    """FSRS v4 spaced repetition scheduler."""

    def __init__(self, weights: list[float] | None = None):
        self.w = weights or DEFAULT_WEIGHTS
        self.request_retention = settings.FSRS_REQUEST_RETENTION
        self.max_interval = settings.FSRS_MAXIMUM_INTERVAL

    def review(self, card: Card, rating: int, review_date: datetime | None = None) -> Tuple[Card, ReviewLog]:
        """Process a review and update card state.

        Args:
            card: Current card state
            rating: 1=Again, 2=Hard, 3=Good, 4=Easy
            review_date: When the review occurred

        Returns:
            (updated_card, review_log)
        """
        now = review_date or datetime.utcnow()
        elapsed_days = (now - card.last_review).days if card.last_review else 0

        log = ReviewLog(
            card_id=card.card_id,
            rating=rating,
            review_date=now,
            elapsed_days=elapsed_days,
            state_before=card.state,
        )

        if card.state == CardState.NEW:
            card = self._init_card(card, rating)
        else:
            retrievability = self._retrievability(card.stability, elapsed_days)
            card.difficulty = self._next_difficulty(card.difficulty, rating)
            card.stability = self._next_stability(
                card.stability, card.difficulty, retrievability, rating
            )

        # Calculate next interval
        interval = self._next_interval(card.stability)
        card.scheduled_days = interval
        card.last_review = now
        card.next_review = now + timedelta(days=interval)
        card.reps += 1

        if rating == 1:  # Again → relearn
            card.state = CardState.RELEARNING
            card.lapses += 1
        else:
            card.state = CardState.REVIEW

        return card, log

    def _init_card(self, card: Card, rating: int) -> Card:
        """Initialize a new card after first review."""
        card.difficulty = self._init_difficulty(rating)
        card.stability = self._init_stability(rating)
        card.state = CardState.LEARNING
        return card

    def _init_difficulty(self, rating: int) -> float:
        """Initial difficulty based on first rating."""
        d = self.w[4] - (rating - 3) * self.w[5]
        return max(1.0, min(10.0, d))

    def _init_stability(self, rating: int) -> float:
        """Initial stability based on first rating."""
        return max(0.1, self.w[rating - 1])

    def _next_difficulty(self, d: float, rating: int) -> float:
        """Update difficulty after review."""
        delta = -(self.w[6]) * (rating - 3)
        d_new = d + delta
        # Mean reversion
        d_new = self.w[7] * self._init_difficulty(3) + (1 - self.w[7]) * d_new
        return max(1.0, min(10.0, d_new))

    def _next_stability(self, s: float, d: float, r: float, rating: int) -> float:
        """Update stability after review."""
        if rating == 1:  # Forgot
            return self.w[11] * (d ** (-self.w[12])) * (((s + 1) ** self.w[13]) - 1) * math.exp((1 - r) * self.w[14])

        # Recalled successfully
        hard_penalty = self.w[15] if rating == 2 else 1.0
        easy_bonus = self.w[16] if rating == 4 else 1.0
        new_s = s * (1 + math.exp(self.w[8]) * (11 - d) * (s ** (-self.w[9])) * (math.exp((1 - r) * self.w[10]) - 1) * hard_penalty * easy_bonus)
        return max(0.1, new_s)

    def _retrievability(self, stability: float, elapsed_days: int) -> float:
        """Calculate probability of recall (retrievability)."""
        if stability <= 0:
            return 0.0
        return (1 + elapsed_days / (9 * stability)) ** (-1)

    def _next_interval(self, stability: float) -> int:
        """Calculate optimal interval for target retention."""
        interval = 9 * stability * (1 / self.request_retention - 1)
        return max(1, min(self.max_interval, round(interval)))

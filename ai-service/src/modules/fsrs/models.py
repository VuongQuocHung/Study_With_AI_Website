"""FSRS Data Models — Card and ReviewLog."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class CardState(str, Enum):
    NEW = "new"
    LEARNING = "learning"
    REVIEW = "review"
    RELEARNING = "relearning"


@dataclass
class Card:
    card_id: str
    state: CardState = CardState.NEW
    stability: float = 0.0
    difficulty: float = 5.0
    reps: int = 0
    lapses: int = 0
    scheduled_days: int = 0
    last_review: datetime | None = None
    next_review: datetime | None = None


@dataclass
class ReviewLog:
    card_id: str
    rating: int
    review_date: datetime
    elapsed_days: int = 0
    state_before: CardState = CardState.NEW

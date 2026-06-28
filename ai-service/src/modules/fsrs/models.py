"""Model dữ liệu nội bộ cho FSRS.

Các dataclass trong file này là dạng Python thuần, dùng bên trong thuật toán.
Schema trả API nằm ở `schemas.py`, còn dữ liệu MongoDB được mapping trong
`repository.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Literal


FSRSStateName = Literal["new", "learning", "review", "relearning"]


class Rating(str, Enum):
    """Mức đánh giá sau một lần ôn tập."""

    AGAIN = "again"
    HARD = "hard"
    GOOD = "good"
    EASY = "easy"

    @property
    def value_int(self) -> int:
        """Quy đổi rating sang thang số quen thuộc của FSRS."""
        return {
            Rating.AGAIN: 1,
            Rating.HARD: 2,
            Rating.GOOD: 3,
            Rating.EASY: 4,
        }[self]


@dataclass
class FSRSState:
    """Trạng thái FSRS của một user-topic.

    Thuộc tính này khớp với nhánh `user_topic_states.fsrs` trong MongoDB.
    """

    state: FSRSStateName = "new"
    difficulty: float = 5.0
    stability: float = 0.0
    retrievability: float = 0.0
    reps: int = 0
    lapses: int = 0
    scheduled_days: int = 0
    elapsed_days: int = 0
    last_review_at: datetime | None = None
    due_at: datetime | None = None

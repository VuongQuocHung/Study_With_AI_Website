"""Schema trả về của BKT service.

Các schema này là contract mới của BKT sau khi chuyển sang MongoDB Atlas.
Chúng tách khỏi `src/core/schemas.py` vì file core hiện còn nhiều schema cũ
từ giai đoạn mock data.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


MasteryLevel = Literal["weak", "average", "good", "very_good", "excellent"]


class BKTTopicUpdate(BaseModel):
    """Kết quả BKT mới nhất cho một user-topic sau khi xử lý attempt."""

    user_id: str
    course_id: str
    topic_id: str

    previous_p_know: float = Field(ge=0, le=1)
    p_know: float = Field(ge=0, le=1)
    mastery_level: MasteryLevel

    p_init: float = Field(ge=0, le=1)
    p_transit: float = Field(ge=0, le=1)
    p_slip: float = Field(ge=0, le=1)
    p_guess: float = Field(ge=0, le=1)

    num_observations: int = Field(ge=0)
    correct_observations: int = Field(ge=0)     # số lần đúng
    incorrect_observations: int = Field(ge=0)   # số lần sai
    skipped_observations: int = Field(ge=0)     # số lần bỏ qua

    is_review_optional: bool
    updated_at: datetime


class BKTAttemptResult(BaseModel):
    """Kết quả tổng sau khi BKT xử lý một exam_attempt."""

    exam_attempt_id: str
    user_id: str
    course_id: str
    updated_topics: list[BKTTopicUpdate]

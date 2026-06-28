"""Schema API cho FSRS."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


RatingValue = Literal["again", "hard", "good", "easy"]
StateValue = Literal["new", "learning", "review", "relearning"]


class FSRSReviewRequest(BaseModel):
    """Request cập nhật FSRS sau một lần review thật."""

    user_id: str
    course_id: str
    topic_id: str
    rating: RatingValue
    reviewed_at: datetime | None = None


class FSRSInitFromBKTRequest(BaseModel):
    """Request khởi tạo lịch ôn từ BKT mastery hiện tại."""

    user_id: str
    course_id: str


class FSRSTopicSchedule(BaseModel):
    """State FSRS trả về cho một topic."""

    user_id: str
    course_id: str
    topic_id: str

    state: StateValue
    difficulty: float
    stability: float
    retrievability: float

    reps: int
    lapses: int
    scheduled_days: int
    elapsed_days: int

    last_review_at: datetime | None
    due_at: datetime | None


class FSRSInitFromBKTResponse(BaseModel):
    """Kết quả khởi tạo lịch ôn từ BKT."""

    user_id: str
    course_id: str
    initialized_topics: list[FSRSTopicSchedule]


class FSRSDueTopicsResponse(BaseModel):
    """Danh sách topic tới hạn cần ôn."""

    user_id: str
    course_id: str | None = None
    due_topics: list[FSRSTopicSchedule]
    total: int = Field(ge=0)

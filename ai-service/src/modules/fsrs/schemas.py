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


# ── Study Plan Response (khớp với frontend StudyPlanResponse) ──

class StudyPlanScheduledItem(BaseModel):
    """Topic cần ôn (yếu/trung bình/tốt), có lịch FSRS."""

    skill_id: str
    skill_name: str | None = None
    subject: str | None = None
    subject_name: str | None = None
    subject_icon: str | None = None
    subject_color: str | None = None
    level: str
    p_mastery: float
    next_review: str  # ISO datetime
    interval_days: int = 0
    stability: float = 0.0
    difficulty: float = 0.0


class StudyPlanOptionalItem(BaseModel):
    """Topic đã chắc (very_good/excellent), ôn thêm nếu muốn."""

    skill_id: str
    skill_name: str | None = None
    subject: str | None = None
    subject_name: str | None = None
    subject_icon: str | None = None
    subject_color: str | None = None
    level: str
    p_mastery: float
    last_reviewed_at: str | None = None
    is_stale: bool = False


class StudyPlanResponse(BaseModel):
    """Response cho GET /study-plan/{student_id}."""

    student_id: str
    subject: str | None = None
    scheduled: list[StudyPlanScheduledItem]
    optional: list[StudyPlanOptionalItem]
    generated_at: str


# ── Tiến độ môn học (Course Progress) ──

class CourseProgressItem(BaseModel):
    """Tiến độ hoàn thành của 1 môn học."""

    course_id: str           # ID gốc của course
    name: str                # Tên hiển thị (VD: "Cơ sở dữ liệu")
    icon: str                # Emoji icon (VD: "🗄️")
    mastered_count: int      # Số topic đã thành thạo (very_good / excellent)
    total_count: int         # Tổng số topic trong course
    progress: int            # Phần trăm hoàn thành (0–100)


class CourseProgressResponse(BaseModel):
    """Response cho GET /course-progress/{student_id}."""

    student_id: str
    courses: list[CourseProgressItem]


# ── Daily study session ──────────────────────────────────────────────

SessionStatus = Literal["active", "completed"]
SessionItemStatus = Literal["pending", "completed", "skipped", "locked"]


class StudySessionItem(BaseModel):
    """Một topic trong phiên ôn tập hằng ngày."""

    topic_id: str
    topic_name: str | None = None
    course_id: str
    course_name: str | None = None
    course_icon: str | None = None
    course_color: str | None = None

    mastery_level: str
    level: str
    p_mastery: float
    reason: str
    priority_score: float

    status: SessionItemStatus
    is_available: bool
    is_optional: bool = False
    is_required: bool = False
    locked_until: datetime | None = None
    due_at: datetime | None = None

    fsrs_state: StateValue | str = "new"
    stability: float = 0.0
    difficulty: float = 5.0
    completed_at: datetime | None = None
    rating: RatingValue | None = None
    daily_attempts: int = 0
    max_daily_attempts: int = 5
    daily_limit_reached: bool = False
    cooldown_until: datetime | None = None


class StudySessionResponse(BaseModel):
    """Phiên học/ôn tập được materialize trong collection `study_sessions`."""

    session_id: str
    user_id: str
    course_id: str | None = None
    date: str
    mode: str
    status: SessionStatus
    daily_limit: int
    preview_limit: int
    optional_limit: int
    available_count: int
    locked_count: int
    completed_count: int
    total_backlog: int
    items: list[StudySessionItem]
    generated_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class StudySessionCompleteItemRequest(BaseModel):
    """Đánh dấu một topic trong session là đã học xong.

    Nếu có rating, service sẽ cập nhật FSRS như một review thật.
    """

    rating: RatingValue | None = None
    reviewed_at: datetime | None = None

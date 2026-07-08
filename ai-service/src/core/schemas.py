"""Shared Pydantic schemas used across modules."""

from pydantic import BaseModel, Field
from typing import List, Optional
from uuid import uuid4
from datetime import datetime
from enum import Enum


# ── Common ──
class DifficultyLevel(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class CompetencyLevel(str, Enum):
    WEAK = "Yếu"
    AVERAGE = "Trung bình"
    GOOD = "Tốt"


# ── BKT Schemas ──
class SkillResponse(BaseModel):
    """One student response to a question for a specific skill."""
    skill_id: str
    is_correct: bool
    question_id: Optional[str] = None
    response_time_ms: Optional[int] = None


class BKTUpdateRequest(BaseModel):
    """Request to update mastery after student responses."""
    student_id: str
    responses: List[SkillResponse]


class SkillMastery(BaseModel):
    """Mastery state for one skill."""
    skill_id: str
    p_mastery: float = Field(ge=0, le=1, description="P(L) — probability of mastery")
    level: str = Field(description="Yếu | Trung bình | Tốt | Thành thạo")
    is_mastered: bool
    attempts: int
    accuracy: float
    predict_correct: float = Field(description="P(correct) on next attempt")


class BKTUpdateResponse(BaseModel):
    student_id: str
    updated_skills: List[SkillMastery]
    weak_skills: List[str] = Field(description="Skills with P(L) < 0.4")


class BKTDashboardRequest(BaseModel):
    student_id: str


class BKTDashboardResponse(BaseModel):
    student_id: str
    skills: List[SkillMastery]
    priority_review: List[dict] = Field(description="Top skills needing review")
    overall_mastery: float = Field(description="Average P(L) across all skills")


# ── FSRS Schemas ──
class Rating(int, Enum):
    AGAIN = 1   # Forgot
    HARD = 2    # Hard
    GOOD = 3    # Good
    EASY = 4    # Easy


class ReviewRequest(BaseModel):
    card_id: str
    student_id: str
    rating: Rating
    review_date: datetime = Field(default_factory=datetime.utcnow)


class ScheduleResponse(BaseModel):
    card_id: str
    next_review: datetime
    interval_days: int
    stability: float
    difficulty: float
    retrievability: float


class ScheduleBatchRequest(BaseModel):
    student_id: str
    date: datetime = Field(default_factory=datetime.utcnow)
    limit: int = Field(default=20, le=100)


# ── Content Schemas ──
class ContentRequest(BaseModel):
    topic: str
    subject: str
    detail_level: str = Field(default="detailed", description="brief | detailed | deep-dive")
    language: str = "vi"


class ContentResponse(BaseModel):
    topic: str
    content: str
    sections: List[dict]
    key_points: List[str]
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class StudyPackageRequest(BaseModel):
    """Yêu cầu sinh nội dung ôn tập + quiz + flashcard cho một topic."""
    student_id: str = "guest"
    topic_id: str = Field(description="topic_id trong MongoDB topics collection")


class QARequest(BaseModel):
    question: str
    student_id: str = "guest"
    session_id: str = Field(
        default_factory=lambda: str(uuid4()),
        min_length=1,
        max_length=128,
    )
    subject: Optional[str] = None
    topic: Optional[str] = None
    conversation_history: List[dict] = Field(default_factory=list)


class QAResponse(BaseModel):
    answer: str
    sources: List[str] = Field(default_factory=list)
    follow_up_suggestions: List[str] = Field(default_factory=list)


class ChatSessionSummary(BaseModel):
    session_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class ChatHistoryMessageResponse(BaseModel):
    role: str
    content: str
    created_at: datetime


# ── Exam Schemas ──
class QuestionType(str, Enum):
    MULTIPLE_CHOICE = "multiple_choice"
    TRUE_FALSE = "true_false"
    FILL_BLANK = "fill_blank"


class ExamGenerateRequest(BaseModel):
    subject: str
    topic: str
    num_questions: int = Field(default=10, ge=1, le=50)
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    question_type: QuestionType = QuestionType.MULTIPLE_CHOICE


class GeneratedQuestion(BaseModel):
    question: str
    options: List[str]
    correct_answer: str
    explanation: str
    difficulty: float
    topic: str
    bloom_level: Optional[str] = None  # remember, understand, apply, analyze


# ── Assessment Schemas (đề đánh giá năng lực ban đầu cho BKT) ──
class AssessmentSubjectInfo(BaseModel):
    subject: str
    name: str
    total_questions: int


class AssessmentQuestionOut(BaseModel):
    """Câu hỏi trả cho frontend — không lộ đáp án đúng/giải thích."""
    id: str
    subject: str
    topics: List[str]
    question: str
    options: dict[str, str]
    difficulty: str


class AssessmentResponse(BaseModel):
    subject: str
    questions: List[AssessmentQuestionOut]


class AssessmentAnswer(BaseModel):
    question_id: str
    selected: str = Field(description="Đáp án sinh viên chọn: A | B | C | D")


class AssessmentSubmitRequest(BaseModel):
    student_id: str
    subject: str
    answers: List[AssessmentAnswer]


class AssessmentResultItem(BaseModel):
    question_id: str
    topics: List[str]
    is_correct: bool
    correct_answer: str
    explanation: str


class AssessmentSubmitResponse(BaseModel):
    student_id: str
    subject: str
    score: float = Field(description="Tỉ lệ câu đúng, từ 0 đến 1")
    results: List[AssessmentResultItem]
    updated_skills: List[SkillMastery]
    weak_skills: List[str] = Field(description="Topic có P(L) < 0.4 sau khi chấm bài")


# ── Study Plan Schemas (BKT → FSRS bridge) ──
class ScheduledReviewItem(BaseModel):
    """Topic Yếu/Trung bình — FSRS đã tính lịch ôn cụ thể."""
    skill_id: str
    subject: Optional[str] = None
    level: str
    p_mastery: float
    next_review: datetime
    interval_days: int
    stability: float
    difficulty: float


class OptionalReviewItem(BaseModel):
    """Topic Tốt/Thành thạo — không ép lịch, chỉ gợi ý ôn thêm."""
    skill_id: str
    subject: Optional[str] = None
    level: str
    p_mastery: float
    last_reviewed_at: Optional[datetime] = None
    is_stale: bool = Field(description="True nếu quá lâu không ôn lại dù P(L) vẫn cao")


class StudyPlanResponse(BaseModel):
    student_id: str
    subject: Optional[str] = None
    scheduled: List[ScheduledReviewItem]
    optional: List[OptionalReviewItem]
    generated_at: datetime = Field(default_factory=datetime.utcnow)


class ExamGenerateResponse(BaseModel):
    subject: str
    topic: str
    questions: List[GeneratedQuestion]
    metadata: dict = Field(default_factory=dict)

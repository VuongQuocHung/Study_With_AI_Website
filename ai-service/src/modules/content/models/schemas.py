from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Dataclass — dùng cho các object đơn giản, không cần validation phức tạp
# NOTE: Document sử dụng langchain_core.documents.Document thay vì tự định nghĩa.
# ---------------------------------------------------------------------------


@dataclass
class Chunk:
    """Một đoạn nhỏ được tách ra từ Document, dùng để embed và retrieve.

    Attributes:
        id: Định danh duy nhất của chunk.
        content: Nội dung text của chunk.
        section_title: Tiêu đề section chứa chunk này (nếu có).
        parent_id: ID của parent chunk (dùng trong chiến lược Parent-Child).
        doc_id: ID của Document gốc chứa chunk này.
        metadata: Dict chứa metadata bổ sung (subject, topics, difficulty...).
    """

    id: str
    content: str
    section_title: str
    parent_id: str | None
    doc_id: str
    metadata: dict = field(default_factory=dict)


@dataclass
class SearchResult:
    """Kết quả trả về từ một bước retrieval (semantic, BM25, hoặc hybrid).

    Attributes:
        id: ID của chunk tương ứng.
        content: Nội dung text của chunk.
        section_title: Tiêu đề section chứa chunk.
        source: file gốc của tài liệu.
        score: Điểm relevance (cao hơn = liên quan hơn).
        metadata: Dict chứa metadata bổ sung.
    """

    id: str
    content: str
    section_title: str
    source: str
    score: float
    metadata: dict = field(default_factory=dict)


@dataclass
class Flashcard:
    """Một flashcard phục vụ active recall.

    Attributes:
        front: Mặt trước — câu hỏi hoặc thuật ngữ.
        back: Mặt sau — câu trả lời hoặc định nghĩa.
        tag: Tag phân loại theo topic.
    """

    front: str
    back: str
    tag: str


@dataclass
class ReviewSession:
    """Một phiên ôn tập trong lịch spaced repetition.

    Attributes:
        topic: Tên chủ đề cần ôn.
        review_date: Ngày dự kiến ôn tập.
        interval_days: Số ngày giữa hai lần ôn.
        priority: Mức ưu tiên (cao hơn = cần ôn sớm hơn).
    """

    topic: str
    review_date: date
    interval_days: int
    priority: float


# ---------------------------------------------------------------------------
# Pydantic BaseModel — dùng cho các object cần validation chặt chẽ
# ---------------------------------------------------------------------------


class ChunkMetadata(BaseModel):
    """Metadata được sinh tự động bởi LLM cho mỗi chunk.

    Attributes:
        subject: Tên môn học bằng tiếng Việt,
            VD: "Cấu trúc dữ liệu và giải thuật", "Lập trình hướng đối tượng".
        topics: Danh sách chủ đề cụ thể trong chunk,
            VD: ["Cây nhị phân", "Duyệt cây theo chiều rộng"].
        difficulty_level: Mức độ khó: "easy", "medium", "hard".
        bloom_level: Cấp độ Bloom: "ghi nhớ", "hiểu", "áp dụng",
            "phân tích", "đánh giá", "sáng tạo".
        has_code: Chunk có chứa đoạn code hay không.
    """

    subject: str
    topics: list[str] = Field(default_factory=list)
    difficulty_level: str
    bloom_level: str
    # has_code: bool = False


class Question(BaseModel):
    """Một câu hỏi trắc nghiệm.

    Attributes:
        text: Nội dung câu hỏi.
        options: Danh sách các lựa chọn (thường 4 lựa chọn).
        correct_index: Index (0-based) của đáp án đúng trong list options.
        topic: Topic liên quan đến câu hỏi.
        bloom_level: Cấp độ Bloom của câu hỏi.
        explanation: Giải thích vì sao đáp án đúng là đúng.
    """

    text: str
    options: list[str]
    correct_index: int
    topic: str
    bloom_level: str
    explanation: str = ""


class Quiz(BaseModel):
    """Một bài trắc nghiệm hoàn chỉnh gồm nhiều câu hỏi.

    Attributes:
        id: Định danh duy nhất của quiz.
        topic: Chủ đề chính của bài quiz.
        questions: Danh sách các câu hỏi.
    """

    id: str
    topic: str
    questions: list[Question]


class AssessmentResult(BaseModel):
    """Kết quả đánh giá năng lực sau khi sinh viên làm quiz.

    Attributes:
        total_score: Điểm tổng từ 0.0 đến 1.0.
        topic_scores: Dict mapping tên topic → điểm (0.0 đến 1.0).
        ability_level: Mức năng lực: "beginner", "intermediate", "advanced".
        weak_topics: Danh sách topic sinh viên còn yếu.
    """

    total_score: float = Field(ge=0.0, le=1.0)
    topic_scores: dict[str, float] = Field(default_factory=dict)
    ability_level: str
    weak_topics: list[str] = Field(default_factory=list)


class StudyPackage(BaseModel):
    """Gói học tập hoàn chỉnh cho một chủ đề, sinh bởi RAGEngine.

    Attributes:
        study_notes: Nội dung ôn tập dạng Markdown.
        flashcards: Danh sách flashcard hỗ trợ active recall.
        quiz: Bài trắc nghiệm để tự đánh giá.
        spaced_repetition_plan: Lịch ôn tập theo phương pháp spaced repetition.
    """

    study_notes: str
    flashcards: list[Flashcard]
    quiz: Quiz
    spaced_repetition_plan: list[ReviewSession]


class StudyMaterials(BaseModel):
    """Nội dung học cho hai mode ôn lý thuyết và flashcard.

    Endpoint này cố ý chưa sinh quiz để phần quiz có thể được phát triển riêng.
    """

    study_notes: str
    flashcards: list[Flashcard]

"""Data-transfer objects for generated learning outputs."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class StudyNote(BaseModel):
    """Generated study notes for a topic.

    Attributes:
        topic: The topic covered.
        content: Formatted study notes (Markdown).
        key_concepts: Extracted key concepts/terms.
        difficulty_level: Target difficulty level.
        source_chunk_ids: IDs of source chunks used.
        generated_at: Generation timestamp.
    """

    topic: str = Field(..., description="Topic covered.")
    content: str = Field(..., description="Formatted study notes (Markdown).")
    key_concepts: List[str] = Field(
        default_factory=list, description="Key concepts."
    )
    difficulty_level: str = Field(
        "intermediate", description="Target difficulty."
    )
    source_chunk_ids: List[str] = Field(
        default_factory=list, description="Source chunk IDs."
    )
    generated_at: datetime = Field(
        default_factory=datetime.utcnow, description="Timestamp."
    )


class Flashcard(BaseModel):
    """A single flashcard.

    Attributes:
        front: The question or term on the front.
        back: The answer or definition on the back.
        tags: Tags for categorisation (topic, skill, difficulty).
        hint: An optional hint for the student.
        source_chunk_id: ID of the source chunk.
    """

    front: str = Field(..., description="Question / term.")
    back: str = Field(..., description="Answer / definition.")
    tags: List[str] = Field(default_factory=list, description="Tags.")
    hint: str = Field("", description="Optional hint.")
    source_chunk_id: str = Field("", description="Source chunk ID.")


class QuizQuestion(BaseModel):
    """A single quiz question.

    Attributes:
        question: The question text.
        question_type: ``"mcq"`` or ``"short_answer"``.
        options: Answer options (for MCQ only).
        correct_answer: The correct answer.
        explanation: Explanation of the correct answer.
        bloom_level: Bloom's taxonomy level.
        difficulty: Difficulty rating.
        source_chunk_id: ID of the source chunk.
    """

    question: str = Field(..., description="Question text.")
    question_type: str = Field("mcq", description="mcq | short_answer.")
    options: List[str] = Field(default_factory=list, description="MCQ options.")
    correct_answer: str = Field(..., description="Correct answer.")
    explanation: str = Field("", description="Answer explanation.")
    bloom_level: str = Field("understand", description="Bloom level.")
    difficulty: str = Field("medium", description="Difficulty rating.")
    source_chunk_id: str = Field("", description="Source chunk ID.")


class Quiz(BaseModel):
    """A complete quiz.

    Attributes:
        topic: Quiz topic.
        questions: List of quiz questions.
        total_points: Total points available.
        time_limit_minutes: Suggested time limit.
        bloom_distribution: Distribution of Bloom levels.
    """

    topic: str = Field(..., description="Quiz topic.")
    questions: List[QuizQuestion] = Field(
        default_factory=list, description="Quiz questions."
    )
    total_points: float = Field(0.0, description="Total points available.")
    time_limit_minutes: int = Field(30, description="Suggested time limit.")
    bloom_distribution: Dict[str, int] = Field(
        default_factory=dict, description="Bloom level → count."
    )


class QuizResult(BaseModel):
    """Result of evaluating a quiz submission.

    Attributes:
        quiz_topic: The quiz topic.
        total_score: Overall score (0.0–1.0).
        per_question_scores: Score for each question.
        bloom_level_scores: Average score per Bloom level.
        feedback: Per-question feedback.
        weak_areas: Identified weak areas.
    """

    quiz_topic: str = Field(..., description="Quiz topic.")
    total_score: float = Field(0.0, description="Overall score 0–1.")
    per_question_scores: List[float] = Field(
        default_factory=list, description="Per-question scores."
    )
    bloom_level_scores: Dict[str, float] = Field(
        default_factory=dict, description="Bloom level → average score."
    )
    feedback: List[str] = Field(
        default_factory=list, description="Per-question feedback."
    )
    weak_areas: List[str] = Field(
        default_factory=list, description="Identified weak areas."
    )


class ReviewSession(BaseModel):
    """A single scheduled review session for spaced repetition.

    Attributes:
        topic: Topic to review.
        scheduled_date: When to review.
        interval_days: Days since last review.
        ease_factor: SM-2 ease factor.
        repetition_number: Current repetition count.
    """

    topic: str = Field(..., description="Topic to review.")
    scheduled_date: datetime = Field(..., description="Scheduled review date.")
    interval_days: int = Field(1, description="Interval in days.")
    ease_factor: float = Field(2.5, description="SM-2 ease factor.")
    repetition_number: int = Field(0, description="Repetition count.")


class StudyPackage(BaseModel):
    """Complete study package returned by RAGEngine.generate_study_content.

    Attributes:
        study_note: Generated study notes.
        flashcards: Generated flashcards.
        quiz: Generated quiz.
        review_sessions: Spaced repetition schedule.
    """

    study_note: StudyNote = Field(..., description="Study notes.")
    flashcards: List[Flashcard] = Field(
        default_factory=list, description="Flashcards."
    )
    quiz: Quiz = Field(..., description="Quiz.")
    review_sessions: List[ReviewSession] = Field(
        default_factory=list, description="Spaced repetition schedule."
    )

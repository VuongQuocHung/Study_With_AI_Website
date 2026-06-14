"""Data-transfer objects for the student domain."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class AssessmentResult(BaseModel):
    """Result of evaluating a student assessment / entry test.

    Attributes:
        student_id: Unique student identifier.
        total_score: Overall score (0.0–1.0).
        topic_scores: Per-topic scores.
        weak_topics: Topics scoring below the threshold.
        strong_topics: Topics scoring above the threshold.
        recommended_level: Suggested ability level.
        evaluated_at: Timestamp of the evaluation.
    """

    student_id: str = Field(..., description="Student identifier.")
    total_score: float = Field(0.0, description="Overall score 0–1.")
    topic_scores: Dict[str, float] = Field(
        default_factory=dict, description="Topic → score."
    )
    weak_topics: List[str] = Field(
        default_factory=list, description="Weak topic names."
    )
    strong_topics: List[str] = Field(
        default_factory=list, description="Strong topic names."
    )
    recommended_level: str = Field(
        "intermediate", description="beginner | intermediate | advanced."
    )
    evaluated_at: datetime = Field(
        default_factory=datetime.utcnow, description="Evaluation timestamp."
    )


class StudySession(BaseModel):
    """Record of a single study session.

    Attributes:
        topic: Topic studied.
        score: Session score (0.0–1.0).
        duration_sec: Duration in seconds.
        timestamp: When the session occurred.
    """

    topic: str = Field(..., description="Topic studied.")
    score: float = Field(0.0, description="Session score 0–1.")
    duration_sec: int = Field(0, description="Duration in seconds.")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Session timestamp."
    )

"""Student profile — stores and updates a student's learning state.

Backed by a relational database (PostgreSQL or SQLite via SQLAlchemy).
"""

from __future__ import annotations

from typing import Dict, List

from content.core.config import Config
from content.student.models import AssessmentResult, StudySession


class StudentProfile:
    """Manages a student's learning state, ability score, and weak topics.

    Persists data to a relational database configured via
    ``config.student.database_url``.

    Args:
        config: The application configuration singleton.
        student_id: Unique student identifier.
    """

    def __init__(self, config: Config, student_id: str) -> None:
        """Load or create the student profile from the database.

        Args:
            config: The application configuration singleton.
            student_id: Unique student identifier.

        Raises:
            StudentNotFoundError: If the student cannot be found and
                auto-creation is disabled.
        """
        ...

    @property
    def student_id(self) -> str:
        """Return the student's unique identifier.

        Returns:
            The student ID string.
        """
        ...

    @property
    def ability_score(self) -> float:
        """Return the student's current overall ability score (0.0–1.0).

        Returns:
            The ability score.
        """
        ...

    def update_from_assessment(self, assessment_result: AssessmentResult) -> None:
        """Recalculate ability score and update weak topics after a test.

        Updates the internal state and persists changes to the database.

        Args:
            assessment_result: The result of the latest assessment.

        Raises:
            AssessmentError: If the update fails.
        """
        ...

    def get_weak_topics(self) -> List[str]:
        """Return the student's current weak topics.

        Returns:
            A list of topic names where the student scores below the
            mastery threshold.
        """
        ...

    def get_strong_topics(self) -> List[str]:
        """Return the student's strong topics.

        Returns:
            A list of topic names where the student has demonstrated mastery.
        """
        ...

    def get_ability_level(self) -> str:
        """Classify the student's ability into a discrete level.

        Returns:
            One of ``"beginner"``, ``"intermediate"``, ``"advanced"``.
        """
        ...

    def record_study_session(
        self, topic: str, score: float, duration_sec: int
    ) -> None:
        """Record a completed study session and update topic mastery.

        Args:
            topic: The topic studied.
            score: Session score (0.0–1.0).
            duration_sec: Duration of the session in seconds.

        Raises:
            AssessmentError: If the record cannot be saved.
        """
        ...

    def get_study_history(self, topic: str | None = None) -> List[StudySession]:
        """Retrieve the student's study history.

        Args:
            topic: If provided, filter sessions for this topic only.

        Returns:
            A list of :class:`StudySession` records, most recent first.
        """
        ...

    def get_topic_scores(self) -> Dict[str, float]:
        """Return the student's current per-topic mastery scores.

        Returns:
            A dictionary mapping topic names to scores (0.0–1.0).
        """
        ...

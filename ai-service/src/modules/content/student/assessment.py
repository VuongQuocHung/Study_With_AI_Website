"""Assessment evaluator — scores entry tests and updates student profiles.

Evaluates student answers against a rubric, computes per-topic scores,
identifies weak areas, and recommends an ability level.
"""

from __future__ import annotations

from typing import List

from content.core.config import Config
from content.student.models import AssessmentResult


class AssessmentEvaluator:
    """Evaluates student assessments and produces :class:`AssessmentResult`.

    Uses a combination of exact matching (for MCQ) and LLM-based
    evaluation (for short-answer questions).

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the evaluator with scoring thresholds.

        Args:
            config: The application configuration singleton.
        """
        ...

    def evaluate(
        self,
        student_id: str,
        questions: List[dict],
        answers: List[str],
    ) -> AssessmentResult:
        """Score a student's assessment and determine weak topics.

        Args:
            student_id: The student's unique identifier.
            questions: List of question dictionaries, each containing
                ``"topic"``, ``"correct_answer"``, ``"type"``
                (``"mcq"`` or ``"short_answer"``).
            answers: The student's submitted answers in the same order.

        Returns:
            An :class:`AssessmentResult` with scores and recommendations.

        Raises:
            AssessmentError: If evaluation fails.
        """
        ...

    def _score_mcq(self, correct: str, answer: str) -> float:
        """Score a multiple-choice question.

        Args:
            correct: The correct answer.
            answer: The student's answer.

        Returns:
            ``1.0`` if correct, ``0.0`` otherwise.
        """
        ...

    def _score_short_answer(self, correct: str, answer: str) -> float:
        """Score a short-answer question using LLM-based evaluation.

        Args:
            correct: The reference answer.
            answer: The student's answer.

        Returns:
            A score between 0.0 and 1.0.

        Raises:
            AssessmentError: If the LLM evaluation fails.
        """
        ...

    def _classify_level(self, total_score: float) -> str:
        """Map total score to an ability level.

        Args:
            total_score: Overall score (0.0–1.0).

        Returns:
            One of ``"beginner"``, ``"intermediate"``, ``"advanced"``.
        """
        ...

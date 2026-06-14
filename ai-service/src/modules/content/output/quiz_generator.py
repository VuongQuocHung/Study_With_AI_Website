"""Quiz generator — creates quizzes aligned to Bloom's Taxonomy.

Distributes questions across Bloom levels based on the student's ability:
beginners receive more Remember/Understand questions, while advanced
students get more Analyse/Evaluate/Create.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from content.core.config import Config
from content.output.models import Quiz, QuizResult
from content.student.profile import StudentProfile


class QuizGenerator:
    """Generates quizzes (MCQ + short-answer) aligned to Bloom's Taxonomy.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the quiz generator.

        Args:
            config: The application configuration singleton.
        """
        ...

    def generate_quiz(
        self,
        topic: str,
        profile: StudentProfile,
        n_questions: int = 10,
    ) -> Quiz:
        """Generate a quiz for a topic at the student's level.

        Automatically determines the Bloom-level distribution based on
        the student's ability:

        - **beginner**: ~60 % Remember/Understand, ~30 % Apply, ~10 % higher
        - **intermediate**: ~30 % Remember/Understand, ~40 % Apply/Analyse,
          ~30 % higher
        - **advanced**: ~10 % Remember/Understand, ~30 % Apply/Analyse,
          ~60 % Evaluate/Create

        Args:
            topic: The quiz topic.
            profile: The student's profile.
            n_questions: Total number of questions.

        Returns:
            A :class:`Quiz` with questions distributed across Bloom levels.

        Raises:
            QuizGenerationError: If quiz generation fails.
        """
        ...

    def evaluate_submission(
        self,
        quiz: Quiz,
        answers: List[str],
    ) -> QuizResult:
        """Evaluate a student's quiz submission.

        Scores MCQ by exact match and short-answer questions using
        LLM-based evaluation.

        Args:
            quiz: The original quiz.
            answers: The student's answers in question order.

        Returns:
            A :class:`QuizResult` with scores, feedback, and weak areas.

        Raises:
            QuizGenerationError: If evaluation fails.
        """
        ...

    def _get_bloom_distribution(
        self,
        ability_level: str,
        n_questions: int,
    ) -> Dict[str, int]:
        """Compute the Bloom-level question distribution.

        Args:
            ability_level: ``"beginner"``, ``"intermediate"``, or
                ``"advanced"``.
            n_questions: Total number of questions.

        Returns:
            A dictionary mapping Bloom level names to question counts.
        """
        ...

    def _generate_questions_for_bloom_level(
        self,
        topic: str,
        bloom_level: str,
        n: int,
    ) -> List[dict]:
        """Generate *n* questions at a specific Bloom level.

        Args:
            topic: Question topic.
            bloom_level: Target Bloom level.
            n: Number of questions to generate.

        Returns:
            A list of question dictionaries.
        """
        ...

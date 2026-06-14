"""Study content generator — produces adaptive study notes and
spaced-repetition schedules tailored to the student's level.
"""

from __future__ import annotations

from typing import List

from content.core.config import Config
from content.output.models import ReviewSession, StudyNote
from content.student.profile import StudentProfile
from content.vectordb.models import SearchResult


class StudyContentGenerator:
    """Generates adaptive study material for a topic at the student's level.

    Uses the :class:`GenerationPipeline` to produce study notes and the
    SM-2 algorithm (or FSRS) to schedule review sessions.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the content generator.

        Args:
            config: The application configuration singleton.
        """
        ...

    def generate_study_notes(
        self,
        topic: str,
        profile: StudentProfile,
        retrieved_chunks: List[SearchResult],
    ) -> StudyNote:
        """Generate adaptive study notes for a topic.

        Adapts vocabulary, depth, and examples to the student's ability
        level. Weak topics receive more detailed explanations.

        Args:
            topic: The topic to generate notes for.
            profile: The student's profile with ability and weak topics.
            retrieved_chunks: Relevant chunks from the retrieval pipeline.

        Returns:
            A :class:`StudyNote` with formatted content.

        Raises:
            ContentGenerationError: If note generation fails.
        """
        ...

    def generate_spaced_repetition_plan(
        self,
        topics: List[str],
        profile: StudentProfile,
    ) -> List[ReviewSession]:
        """Create a spaced-repetition review schedule.

        Uses the SM-2 algorithm (or FSRS, depending on
        ``config.output.spaced_repetition_algorithm``) to compute
        optimal review intervals based on the student's past performance.

        Args:
            topics: Topics to include in the schedule.
            profile: The student's profile with study history.

        Returns:
            A chronologically ordered list of :class:`ReviewSession`.

        Raises:
            ContentGenerationError: If schedule generation fails.
        """
        ...

    def _compute_sm2_schedule(
        self,
        topic: str,
        current_ease: float,
        current_interval: int,
        repetition: int,
        score: float,
    ) -> ReviewSession:
        """Compute the next review session using the SM-2 algorithm.

        Args:
            topic: The topic being scheduled.
            current_ease: Current ease factor.
            current_interval: Current interval in days.
            repetition: Current repetition number.
            score: Score on the last review (0.0–1.0, mapped to 0–5).

        Returns:
            The next :class:`ReviewSession`.
        """
        ...

"""Flashcard generator — produces Anki-compatible flashcards from
study notes or retrieved context.
"""

from __future__ import annotations

from typing import List

from content.core.config import Config
from content.output.models import Flashcard, StudyNote


class FlashcardGenerator:
    """Generates flashcards from study notes or raw chunks.

    Each flashcard has a front (question/term), back (answer/definition),
    tags (topic, skill, difficulty), and an optional hint field.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the flashcard generator.

        Args:
            config: The application configuration singleton.
        """
        ...

    def generate(
        self,
        study_note: StudyNote,
        n_cards: int = 10,
    ) -> List[Flashcard]:
        """Generate flashcards from a study note.

        Uses the LLM to extract key terms, definitions, and relationships
        from the study note and formats them as flashcards.

        Args:
            study_note: The source study note.
            n_cards: Number of flashcards to generate.

        Returns:
            A list of :class:`Flashcard` instances.

        Raises:
            ContentGenerationError: If flashcard generation fails.
        """
        ...

    def export_anki(self, flashcards: List[Flashcard], output_path: str) -> None:
        """Export flashcards to an Anki-compatible format.

        Writes the flashcards as a tab-separated file that can be
        imported into Anki.

        Args:
            flashcards: Flashcards to export.
            output_path: Path to the output file.

        Raises:
            FlashcardExportError: If the file cannot be written.
        """
        ...

    def export_csv(self, flashcards: List[Flashcard], output_path: str) -> None:
        """Export flashcards to CSV format.

        Args:
            flashcards: Flashcards to export.
            output_path: Path to the output CSV file.

        Raises:
            FlashcardExportError: If the file cannot be written.
        """
        ...

    def export_json(self, flashcards: List[Flashcard], output_path: str) -> None:
        """Export flashcards to JSON format.

        Args:
            flashcards: Flashcards to export.
            output_path: Path to the output JSON file.

        Raises:
            FlashcardExportError: If the file cannot be written.
        """
        ...

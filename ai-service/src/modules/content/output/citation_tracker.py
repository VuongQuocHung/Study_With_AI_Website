"""Citation tracker — maps generated text back to source chunks.

Enables transparency by showing the student exactly which source
material was used to generate each part of an answer.
"""

from __future__ import annotations

from typing import Dict, List

from content.core.config import Config
from content.vectordb.models import SearchResult


class CitationTracker:
    """Tracks and maps generated text segments to their source chunks.

    Parses citation markers in LLM output (e.g. ``[1]``, ``[2]``) and
    resolves them to actual source chunk IDs and content.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the citation tracker.

        Args:
            config: The application configuration singleton.
        """
        ...

    def extract_citations(
        self,
        generated_text: str,
        source_chunks: List[SearchResult],
    ) -> Dict[int, List[str]]:
        """Extract citation mappings from LLM-generated text.

        Parses inline citation markers (e.g. ``[1]``, ``[2]``) and maps
        them to the source chunk IDs that were provided in the prompt
        context.

        Args:
            generated_text: The LLM-generated answer with inline citations.
            source_chunks: The source chunks that were injected into the
                prompt (in order, so ``[1]`` maps to ``source_chunks[0]``).

        Returns:
            A dictionary mapping sentence/paragraph index to a list of
            source chunk IDs.

        Raises:
            ContentGenerationError: If citation parsing fails.
        """
        ...

    def verify_citations(
        self,
        generated_text: str,
        citations: Dict[int, List[str]],
        source_chunks: List[SearchResult],
    ) -> List[bool]:
        """Verify that cited claims are actually supported by the sources.

        Uses semantic similarity to check if each cited sentence is
        entailed by the referenced chunk.

        Args:
            generated_text: The generated text.
            citations: Citation mappings from :meth:`extract_citations`.
            source_chunks: The original source chunks.

        Returns:
            A list of booleans, one per citation, indicating whether the
            citation is valid.
        """
        ...

    def format_citations(
        self,
        citations: Dict[int, List[str]],
        source_chunks: List[SearchResult],
    ) -> str:
        """Format citations as a human-readable footnote block.

        Args:
            citations: Citation mappings.
            source_chunks: The original source chunks.

        Returns:
            A formatted string with numbered references.
        """
        ...

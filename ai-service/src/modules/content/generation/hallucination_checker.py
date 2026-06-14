"""Hallucination checker — verifies LLM outputs for faithfulness.

Uses a self-consistency approach: generate multiple candidate answers
and flag the response if agreement drops below a threshold.
"""

from __future__ import annotations

from typing import List

from content.core.config import Config
from content.vectordb.models import SearchResult


class HallucinationChecker:
    """Detects potential hallucinations in LLM-generated answers.

    Strategy ``self_consistency``:
        1. Generate *n* candidate answers for the same prompt.
        2. Measure pairwise agreement (e.g. ROUGE / semantic similarity).
        3. Flag if average agreement < ``config.hallucination.consistency_threshold``.

    Strategy ``nli``:
        1. For each claim in the answer, check NLI entailment against
           the source chunks.
        2. Flag if any claim is contradicted.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the checker with strategy and threshold from config.

        Args:
            config: The application configuration singleton.
        """
        ...

    def check(
        self,
        answer: str,
        prompt: str,
        source_chunks: List[SearchResult],
    ) -> bool:
        """Check whether the answer is likely a hallucination.

        Args:
            answer: The LLM-generated answer to verify.
            prompt: The prompt that produced the answer.
            source_chunks: The retrieved source chunks used as context.

        Returns:
            ``True`` if the answer passes the check (no hallucination
            detected), ``False`` if it fails.

        Raises:
            HallucinationDetectedError: Optionally raised when
                hallucination is detected and strict mode is on.
        """
        ...

    def _self_consistency_check(
        self,
        answer: str,
        prompt: str,
        n_samples: int,
    ) -> float:
        """Run self-consistency check and return the agreement score.

        Args:
            answer: The primary answer.
            prompt: The prompt to regenerate answers from.
            n_samples: Number of additional samples to generate.

        Returns:
            Average pairwise agreement score (0.0–1.0).
        """
        ...

    def _nli_check(
        self,
        answer: str,
        source_chunks: List[SearchResult],
    ) -> float:
        """Run NLI-based check and return the entailment score.

        Args:
            answer: The answer to verify.
            source_chunks: Source chunks to check entailment against.

        Returns:
            Fraction of claims entailed by the sources (0.0–1.0).
        """
        ...

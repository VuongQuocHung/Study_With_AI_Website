"""Abstract base class for result-fusion strategies."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from content.vectordb.models import SearchResult


class AbstractFusion(ABC):
    """Interface for merging multiple ranked result lists into one.

    Concrete implementations (RRF, MMR) provide different trade-offs
    between relevance and diversity.
    """

    @abstractmethod
    def fuse(self, *args, **kwargs) -> List[SearchResult]:
        """Merge ranked lists into a single ranked list.

        Subclasses define the exact signature based on their algorithm.

        Returns:
            A single merged and re-ranked list of :class:`SearchResult`.

        Raises:
            FusionError: If fusion fails.
        """
        ...

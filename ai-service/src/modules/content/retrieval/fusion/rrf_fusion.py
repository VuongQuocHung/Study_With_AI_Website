"""Reciprocal Rank Fusion (RRF) strategy.

Combines ranked lists from multiple retrievers into a single ranked list
using the formula:

    ``Score(d) = Σ 1 / (k + rank_i(d))``

where *k* is a smoothing constant (default 60).
"""

from __future__ import annotations

from typing import List

from content.retrieval.fusion.base_fusion import AbstractFusion
from content.vectordb.models import SearchResult


class RRFFusion(AbstractFusion):
    """Reciprocal Rank Fusion.

    A simple, effective method for merging multiple ranked lists without
    needing score normalisation.  Robust across heterogeneous retrievers.
    """

    def fuse(
        self,
        ranked_lists: List[List[SearchResult]],
        k: int = 60,
    ) -> List[SearchResult]:
        """Merge ranked lists using Reciprocal Rank Fusion.

        Each document's fused score is the sum of
        ``1 / (k + rank_i(d))`` across all lists where it appears.
        Documents are sorted by fused score descending.

        Args:
            ranked_lists: A list of ranked result lists, one per retriever.
            k: Smoothing constant.  Larger values reduce the influence of
                high-ranking results.  Defaults to ``60``.

        Returns:
            A single merged list of :class:`SearchResult` sorted by fused
            score.

        Raises:
            FusionError: If fusion fails.
        """
        ...

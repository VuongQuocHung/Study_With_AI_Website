"""Maximal Marginal Relevance (MMR) fusion strategy.

Balances relevance with diversity to avoid selecting redundant chunks:

    ``MMR = argmax [ λ · sim(q, d) − (1 − λ) · max sim(d, already_selected) ]``

Higher *λ* favours relevance; lower *λ* favours diversity.
"""

from __future__ import annotations

from typing import List

from content.retrieval.fusion.base_fusion import AbstractFusion
from content.vectordb.models import SearchResult


class MMRFusion(AbstractFusion):
    """Maximal Marginal Relevance.

    Iteratively selects documents that are both relevant to the query
    and diverse with respect to already-selected documents.
    """

    def fuse(
        self,
        candidates: List[SearchResult],
        query_vector: List[float],
        lambda_param: float = 0.5,
        top_k: int = 5,
    ) -> List[SearchResult]:
        """Select top-k results using Maximal Marginal Relevance.

        At each step, the candidate that maximises the MMR criterion is
        added to the selected set.

        Args:
            candidates: All candidate :class:`SearchResult` instances
                (must have ``embedding`` populated).
            query_vector: The query embedding vector.
            lambda_param: Trade-off parameter between relevance (1.0)
                and diversity (0.0).  Defaults to ``0.5``.
            top_k: Number of results to select.  Defaults to ``5``.

        Returns:
            A list of *top_k* :class:`SearchResult` ordered by selection.

        Raises:
            FusionError: If fusion fails or embeddings are missing.
        """
        ...

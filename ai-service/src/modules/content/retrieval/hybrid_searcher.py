"""Hybrid searcher — combines semantic and BM25 retrieval using
LangChain's ``EnsembleRetriever``.

``EnsembleRetriever`` merges results from multiple retrievers
(VectorStoreRetriever + BM25Retriever) with configurable weights.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain.retrievers import EnsembleRetriever

from content.core.config import Config


class HybridSearcher:
    """Performs hybrid semantic + BM25 search via ``EnsembleRetriever``.

    Combines a ``VectorStoreRetriever`` (dense) and a ``BM25Retriever``
    (sparse) with weights from ``config.retrieval.hybrid_weights``.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the ensemble retriever from vector store + BM25.

        Args:
            config: The application configuration singleton.
        """
        ...

    def search(
        self,
        query: str,
        top_k: int = 10,
        filter: Optional[Dict] = None,
    ) -> List[Document]:
        """Execute a hybrid search using ``EnsembleRetriever``.

        Args:
            query: The search query.
            top_k: Maximum number of results after fusion.
            filter: Optional metadata filter (applied to semantic search).

        Returns:
            A fused, ranked list of LangChain ``Document`` instances.

        Raises:
            RetrievalError: If the search fails.
        """
        ...

    def get_ensemble_retriever(self) -> EnsembleRetriever:
        """Return the underlying ``EnsembleRetriever``.

        Can be used directly in LangChain chains / LCEL pipelines.

        Returns:
            The ``EnsembleRetriever`` instance.
        """
        ...

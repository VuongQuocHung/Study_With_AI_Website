"""BM25 sparse keyword retriever — wraps LangChain's ``BM25Retriever``.

Uses ``langchain_community.retrievers.BM25Retriever`` which internally
uses the ``rank-bm25`` library for in-memory BM25 scoring.
"""

from __future__ import annotations

from typing import List

from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document

from content.core.config import Config


class BM25Index:
    """Sparse keyword retriever using LangChain's ``BM25Retriever``.

    Wraps ``BM25Retriever.from_documents()`` for simple in-memory BM25.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the BM25 retriever (initially empty).

        Args:
            config: The application configuration singleton.
        """
        ...

    def add(self, documents: List[Document]) -> None:
        """Index a batch of LangChain Documents for BM25 retrieval.

        Rebuilds the internal ``BM25Retriever`` from all indexed documents.

        Args:
            documents: Documents to index.

        Raises:
            RetrievalError: If indexing fails.
        """
        ...

    def search(self, query: str, top_k: int = 10) -> List[Document]:
        """Retrieve documents matching the BM25-scored keyword query.

        Delegates to ``BM25Retriever.invoke()``.

        Args:
            query: The raw search query string.
            top_k: Maximum number of results to return.

        Returns:
            A list of LangChain ``Document`` ranked by BM25 score.

        Raises:
            RetrievalError: If the search fails.
        """
        ...

    def get_retriever(self) -> BM25Retriever:
        """Return the underlying LangChain ``BM25Retriever``.

        Can be used directly in ``EnsembleRetriever`` for hybrid search.

        Returns:
            The ``BM25Retriever`` instance.
        """
        ...

    def rebuild(self, documents: List[Document]) -> None:
        """Clear the index and rebuild from scratch.

        Args:
            documents: All documents to re-index.

        Raises:
            RetrievalError: If rebuilding fails.
        """
        ...

"""Weaviate — wraps ``langchain_weaviate.WeaviateVectorStore``.

Singleton client connecting to a Weaviate cluster.
"""

from __future__ import annotations

import threading
from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore

from content.core.config import Config
from content.vectordb.base import AbstractVectorDB


class WeaviateDB(AbstractVectorDB):
    """Singleton Weaviate client using ``langchain_weaviate``.

    Connects to ``config.vectordb.weaviate.url``.

    Args:
        config: The application configuration singleton.
    """

    _instance: Optional[WeaviateDB] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, config: Config) -> WeaviateDB:
        """Return the singleton instance.

        Args:
            config: The application configuration singleton.

        Returns:
            WeaviateDB: The singleton client.
        """
        ...

    def __init__(self, config: Config) -> None:
        """Initialise ``WeaviateVectorStore`` from ``langchain_weaviate``.

        Args:
            config: The application configuration singleton.

        Raises:
            VectorDBConnectionError: If the connection fails.
        """
        ...

    def get_vectorstore(self) -> VectorStore:
        """Return the ``WeaviateVectorStore`` instance.

        Returns:
            The LangChain ``WeaviateVectorStore``.
        """
        ...

    def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to Weaviate.

        Args:
            documents: LangChain ``Document`` instances.

        Returns:
            List of assigned IDs.
        """
        ...

    def similarity_search(
        self, query: str, k: int = 10, filter: Optional[Dict] = None,
    ) -> List[Document]:
        """Search Weaviate.

        Args:
            query: Query text.
            k: Max results.
            filter: Optional metadata filter.

        Returns:
            Ranked ``Document`` list.
        """
        ...

    def similarity_search_with_score(
        self, query: str, k: int = 10, filter: Optional[Dict] = None,
    ) -> List[tuple[Document, float]]:
        """Search with scores.

        Args:
            query: Query text.
            k: Max results.
            filter: Optional metadata filter.

        Returns:
            List of ``(Document, score)`` tuples.
        """
        ...

    def as_retriever(self, **kwargs) -> object:
        """Return a LangChain retriever for Weaviate.

        Args:
            **kwargs: Retriever configuration.

        Returns:
            A ``VectorStoreRetriever``.
        """
        ...

    def delete(self, ids: List[str]) -> None:
        """Delete documents from Weaviate.

        Args:
            ids: Document IDs to remove.
        """
        ...

    def health_check(self) -> bool:
        """Check Weaviate connectivity.

        Returns:
            ``True`` if reachable.
        """
        ...

    def count(self) -> int:
        """Return vector count in Weaviate.

        Returns:
            The vector count.
        """
        ...

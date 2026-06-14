"""Qdrant Cloud vector database — wraps ``langchain_qdrant.QdrantVectorStore``.

Singleton client connecting to a managed Qdrant Cloud cluster.
"""

from __future__ import annotations

import threading
from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore

from content.core.config import Config
from content.vectordb.base import AbstractVectorDB


class QdrantCloudDB(AbstractVectorDB):
    """Singleton Qdrant Cloud client using ``langchain_qdrant``.

    Internally creates a ``QdrantVectorStore`` instance connected to
    ``config.vectordb.qdrant_cloud.url``.

    Args:
        config: The application configuration singleton.
    """

    _instance: Optional[QdrantCloudDB] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, config: Config) -> QdrantCloudDB:
        """Return the singleton instance.

        Args:
            config: The application configuration singleton.

        Returns:
            QdrantCloudDB: The singleton client.
        """
        ...

    def __init__(self, config: Config) -> None:
        """Initialise the ``QdrantVectorStore`` from ``langchain_qdrant``.

        Args:
            config: The application configuration singleton.

        Raises:
            VectorDBConnectionError: If the connection fails.
        """
        ...

    def get_vectorstore(self) -> VectorStore:
        """Return the ``QdrantVectorStore`` instance.

        Returns:
            The LangChain ``QdrantVectorStore``.
        """
        ...

    def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to Qdrant Cloud.

        Args:
            documents: LangChain ``Document`` instances.

        Returns:
            List of assigned IDs.

        Raises:
            VectorDBUpsertError: If the upsert fails.
        """
        ...

    def similarity_search(
        self, query: str, k: int = 10, filter: Optional[Dict] = None,
    ) -> List[Document]:
        """Search Qdrant Cloud for similar documents.

        Args:
            query: Query text.
            k: Max results.
            filter: Optional metadata filter.

        Returns:
            Ranked list of ``Document`` instances.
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
        """Return a LangChain retriever for Qdrant.

        Args:
            **kwargs: Retriever configuration.

        Returns:
            A ``VectorStoreRetriever``.
        """
        ...

    def delete(self, ids: List[str]) -> None:
        """Delete documents from Qdrant Cloud.

        Args:
            ids: Document IDs to remove.
        """
        ...

    def health_check(self) -> bool:
        """Check Qdrant Cloud connectivity.

        Returns:
            ``True`` if reachable.
        """
        ...

    def count(self) -> int:
        """Return vector count in Qdrant Cloud.

        Returns:
            The vector count.
        """
        ...

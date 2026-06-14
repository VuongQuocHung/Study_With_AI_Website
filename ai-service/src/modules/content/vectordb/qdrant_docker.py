"""Qdrant Docker (self-hosted) — wraps ``langchain_qdrant.QdrantVectorStore``.

Singleton client connecting to a local Qdrant instance.
"""

from __future__ import annotations

import threading
from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore

from content.core.config import Config
from content.vectordb.base import AbstractVectorDB


class QdrantDockerDB(AbstractVectorDB):
    """Singleton Qdrant Docker client using ``langchain_qdrant``.

    Connects to ``config.vectordb.qdrant_docker.host:port``.

    Args:
        config: The application configuration singleton.
    """

    _instance: Optional[QdrantDockerDB] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, config: Config) -> QdrantDockerDB:
        """Return the singleton instance.

        Args:
            config: The application configuration singleton.

        Returns:
            QdrantDockerDB: The singleton client.
        """
        ...

    def __init__(self, config: Config) -> None:
        """Initialise ``QdrantVectorStore`` for a local Docker instance.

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
        """Add documents to local Qdrant.

        Args:
            documents: LangChain ``Document`` instances.

        Returns:
            List of assigned IDs.
        """
        ...

    def similarity_search(
        self, query: str, k: int = 10, filter: Optional[Dict] = None,
    ) -> List[Document]:
        """Search local Qdrant.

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
        """Return a LangChain retriever.

        Args:
            **kwargs: Retriever configuration.

        Returns:
            A ``VectorStoreRetriever``.
        """
        ...

    def delete(self, ids: List[str]) -> None:
        """Delete documents from local Qdrant.

        Args:
            ids: Document IDs to remove.
        """
        ...

    def health_check(self) -> bool:
        """Check local Qdrant connectivity.

        Returns:
            ``True`` if reachable.
        """
        ...

    def count(self) -> int:
        """Return vector count.

        Returns:
            The vector count.
        """
        ...

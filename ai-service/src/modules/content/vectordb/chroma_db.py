"""ChromaDB — wraps ``langchain_chroma.Chroma``.

Singleton client using a local persistent Chroma database.
"""

from __future__ import annotations

import threading
from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.vectorstores import VectorStore

from content.core.config import Config
from content.vectordb.base import AbstractVectorDB


class ChromaDB(AbstractVectorDB):
    """Singleton ChromaDB client using ``langchain_chroma``.

    Uses ``config.vectordb.chroma.persist_directory`` for local storage.

    Args:
        config: The application configuration singleton.
    """

    _instance: Optional[ChromaDB] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, config: Config) -> ChromaDB:
        """Return the singleton instance.

        Args:
            config: The application configuration singleton.

        Returns:
            ChromaDB: The singleton client.
        """
        ...

    def __init__(self, config: Config) -> None:
        """Initialise ``Chroma`` from ``langchain_chroma``.

        Args:
            config: The application configuration singleton.

        Raises:
            VectorDBConnectionError: If initialisation fails.
        """
        ...

    def get_vectorstore(self) -> VectorStore:
        """Return the ``Chroma`` vector store instance.

        Returns:
            The LangChain ``Chroma`` instance.
        """
        ...

    def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to ChromaDB.

        Args:
            documents: LangChain ``Document`` instances.

        Returns:
            List of assigned IDs.
        """
        ...

    def similarity_search(
        self, query: str, k: int = 10, filter: Optional[Dict] = None,
    ) -> List[Document]:
        """Search ChromaDB.

        Args:
            query: Query text.
            k: Max results.
            filter: Optional metadata filter (ChromaDB ``where`` clause).

        Returns:
            Ranked ``Document`` list.
        """
        ...

    def similarity_search_with_score(
        self, query: str, k: int = 10, filter: Optional[Dict] = None,
    ) -> List[tuple[Document, float]]:
        """Search ChromaDB with distance scores.

        Args:
            query: Query text.
            k: Max results.
            filter: Optional metadata filter.

        Returns:
            List of ``(Document, score)`` tuples.
        """
        ...

    def as_retriever(self, **kwargs) -> object:
        """Return a LangChain retriever for Chroma.

        Args:
            **kwargs: Retriever configuration.

        Returns:
            A ``VectorStoreRetriever``.
        """
        ...

    def delete(self, ids: List[str]) -> None:
        """Delete documents from ChromaDB.

        Args:
            ids: Document IDs to remove.
        """
        ...

    def health_check(self) -> bool:
        """Check ChromaDB availability.

        Returns:
            ``True`` if available.
        """
        ...

    def count(self) -> int:
        """Return vector count in ChromaDB.

        Returns:
            The vector count.
        """
        ...

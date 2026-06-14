"""Abstract base class for all vector database backends.

Wraps LangChain's ``VectorStore`` interface with additional lifecycle
methods (health check, count, collection management).  Concrete
implementations delegate storage/retrieval to LangChain vector store
classes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import VectorStore

from content.vectordb.models import MetadataFilter, SearchResult


class AbstractVectorDB(ABC):
    """Abstract wrapper combining LangChain VectorStore with lifecycle ops.

    All concrete DB classes (Qdrant, Chroma, Weaviate) implement this
    interface.  The underlying LangChain ``VectorStore`` handles
    embedding + storage automatically.
    """

    @abstractmethod
    def get_vectorstore(self) -> VectorStore:
        """Return the underlying LangChain ``VectorStore`` instance.

        This is the object to pass to LangChain retrievers, chains, etc.

        Returns:
            A LangChain ``VectorStore`` instance.
        """
        ...

    @abstractmethod
    def add_documents(self, documents: List[Document]) -> List[str]:
        """Add documents to the vector store.

        Embedding is handled automatically by the LangChain store.

        Args:
            documents: LangChain ``Document`` instances to store.

        Returns:
            List of IDs assigned to the stored documents.

        Raises:
            VectorDBUpsertError: If the upsert operation fails.
        """
        ...

    @abstractmethod
    def similarity_search(
        self,
        query: str,
        k: int = 10,
        filter: Optional[Dict] = None,
    ) -> List[Document]:
        """Search for documents similar to the query string.

        Delegates to ``VectorStore.similarity_search()``.

        Args:
            query: The query text (embedded internally).
            k: Maximum number of results.
            filter: Optional metadata filter dict.

        Returns:
            A ranked list of LangChain ``Document`` instances.

        Raises:
            VectorDBQueryError: If the query fails.
        """
        ...

    @abstractmethod
    def similarity_search_with_score(
        self,
        query: str,
        k: int = 10,
        filter: Optional[Dict] = None,
    ) -> List[tuple[Document, float]]:
        """Search with similarity scores.

        Args:
            query: The query text.
            k: Maximum number of results.
            filter: Optional metadata filter dict.

        Returns:
            A list of ``(Document, score)`` tuples.

        Raises:
            VectorDBQueryError: If the query fails.
        """
        ...

    @abstractmethod
    def as_retriever(self, **kwargs) -> object:
        """Return a LangChain ``VectorStoreRetriever``.

        Convenience method for plugging into LangChain chains / LCEL.

        Args:
            **kwargs: Passed to ``VectorStore.as_retriever()``.

        Returns:
            A LangChain retriever instance.
        """
        ...

    @abstractmethod
    def delete(self, ids: List[str]) -> None:
        """Delete documents by their IDs.

        Args:
            ids: List of document IDs to remove.

        Raises:
            VectorDBQueryError: If the deletion fails.
        """
        ...

    @abstractmethod
    def health_check(self) -> bool:
        """Verify that the database is reachable and operational.

        Returns:
            ``True`` if healthy, ``False`` otherwise.
        """
        ...

    @abstractmethod
    def count(self) -> int:
        """Return the total number of vectors stored.

        Returns:
            The vector count.
        """
        ...

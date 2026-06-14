"""Document-level summary index.

Stores LLM-generated summaries for each document and enables
summary-based retrieval — useful for questions that span multiple
sections or require document-level context.
"""

from __future__ import annotations

from typing import List, Optional

from content.core.config import Config
from content.ingestion.models import Document
from content.vectordb.models import SearchResult


class DocumentSummaryIndex:
    """Maintains a mapping from document IDs to their LLM-generated summaries.

    Supports semantic search over summaries to identify which documents
    are relevant before drilling into individual chunks.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the summary index.

        Args:
            config: The application configuration singleton.
        """
        ...

    def add(self, document_id: str, summary: str, embedding: List[float]) -> None:
        """Add or update a document summary.

        Args:
            document_id: Unique document identifier.
            summary: LLM-generated summary text.
            embedding: Dense embedding of the summary.

        Raises:
            VectorDBUpsertError: If storage fails.
        """
        ...

    def search(self, query_vector: List[float], top_k: int = 5) -> List[SearchResult]:
        """Find documents whose summaries are most relevant to the query.

        Args:
            query_vector: Embedding of the query.
            top_k: Maximum number of results.

        Returns:
            Ranked list of :class:`SearchResult` with document-level
            scores.

        Raises:
            RetrievalError: If the search fails.
        """
        ...

    def get_summary(self, document_id: str) -> Optional[str]:
        """Retrieve the stored summary for a document.

        Args:
            document_id: The document identifier.

        Returns:
            The summary string, or ``None`` if not found.
        """
        ...

    def remove(self, document_id: str) -> None:
        """Remove a document summary from the index.

        Args:
            document_id: The document identifier.

        Raises:
            RetrievalError: If removal fails.
        """
        ...

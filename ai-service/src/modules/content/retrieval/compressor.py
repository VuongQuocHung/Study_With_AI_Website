"""Contextual compressor — wraps LangChain's
``ContextualCompressionRetriever`` to reduce retrieved context.

Supports two strategies:
    - ``llm_extract``: ``LLMChainExtractor`` — LLM extracts relevant parts
    - ``embeddings_filter``: ``EmbeddingsFilter`` — filters by similarity
"""

from __future__ import annotations

from typing import List, Optional

from langchain_core.documents import Document
from langchain.retrievers import ContextualCompressionRetriever
from langchain.retrievers.document_compressors import (
    EmbeddingsFilter,
    LLMChainExtractor,
)

from content.core.config import Config


class ContextualCompressor:
    """Compresses retrieved chunks using LangChain compressors.

    Wraps ``ContextualCompressionRetriever`` with either
    ``LLMChainExtractor`` (LLM-based) or ``EmbeddingsFilter``
    (similarity-based), controlled by ``config.compressor.strategy``.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the compressor with the configured strategy.

        Args:
            config: The application configuration singleton.
        """
        ...

    def compress(
        self,
        query: str,
        documents: List[Document],
    ) -> List[Document]:
        """Compress retrieved documents to the most relevant content.

        Args:
            query: The original student query.
            documents: Retrieved documents to compress.

        Returns:
            A list of documents with compressed content.

        Raises:
            RetrievalError: If compression fails.
        """
        ...

    def as_compression_retriever(self, base_retriever) -> ContextualCompressionRetriever:
        """Wrap a base retriever with contextual compression.

        Args:
            base_retriever: A LangChain retriever to wrap.

        Returns:
            A ``ContextualCompressionRetriever`` instance.
        """
        ...

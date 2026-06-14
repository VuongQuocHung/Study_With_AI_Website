"""Cross-encoder reranker — wraps ``langchain.retrievers.document_compressors``
``CrossEncoderReranker`` for second-stage result refinement.

Uses a cross-encoder model via LangChain's
``ContextualCompressionRetriever`` + ``CrossEncoderReranker`` compressor.
"""

from __future__ import annotations

from typing import List

from langchain_core.documents import Document

from content.core.config import Config


class CrossEncoderReranker:
    """Re-scores (query, chunk) pairs using a cross-encoder via LangChain.

    Wraps LangChain's ``CrossEncoderReranker`` document compressor,
    using a ``HuggingFaceCrossEncoder`` model (e.g. ``ms-marco-MiniLM-L-6-v2``).

    Can be used standalone or as part of a
    ``ContextualCompressionRetriever``.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Load the cross-encoder model via LangChain.

        Uses ``langchain_community.cross_encoders.HuggingFaceCrossEncoder``
        and wraps it with ``CrossEncoderReranker`` compressor.

        Args:
            config: The application configuration singleton.

        Raises:
            RerankError: If the model cannot be loaded.
        """
        ...

    def rerank(
        self,
        query: str,
        candidates: List[Document],
        top_k: int = 5,
    ) -> List[Document]:
        """Re-rank candidate documents using the cross-encoder.

        Args:
            query: The original query string.
            candidates: Candidate documents from initial retrieval.
            top_k: Number of top results to return.

        Returns:
            The top *top_k* documents reranked by cross-encoder score.

        Raises:
            RerankError: If the reranking model fails.
        """
        ...

    def as_compression_retriever(self, base_retriever) -> object:
        """Wrap a base retriever with cross-encoder compression.

        Returns a ``ContextualCompressionRetriever`` that first retrieves
        via *base_retriever*, then reranks with the cross-encoder.

        Args:
            base_retriever: A LangChain retriever to wrap.

        Returns:
            A ``ContextualCompressionRetriever`` instance.
        """
        ...

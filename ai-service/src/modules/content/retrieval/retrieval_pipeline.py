"""Retrieval pipeline — orchestrates query transformation, hybrid search,
reranking, and compression using LangChain components.

Composes LangChain retrievers into a pipeline:
    QueryTransformer → EnsembleRetriever → CrossEncoderReranker
    → ContextualCompressionRetriever
"""

from __future__ import annotations

from typing import Dict, List, Optional

from langchain_core.documents import Document

from content.core.config import Config


class RetrievalPipeline:
    """End-to-end retrieval pipeline using LangChain.

    Wires together:
        - :class:`QueryTransformer` (LangChain LLM chains)
        - :class:`HybridSearcher` (``EnsembleRetriever``)
        - :class:`CrossEncoderReranker` (``ContextualCompressionRetriever``)
        - :class:`ContextualCompressor` (``LLMChainExtractor`` / ``EmbeddingsFilter``)

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise all retrieval sub-components.

        Args:
            config: The application configuration singleton.
        """
        ...

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        filter: Optional[Dict] = None,
        transform_strategy: str | None = None,
    ) -> List[Document]:
        """Run the full retrieval pipeline.

        Steps:
            1. Transform the query (decompose / HyDE / step-back).
            2. For each sub-query, run hybrid search via ``EnsembleRetriever``.
            3. Rerank candidates with the cross-encoder.
            4. Compress context to the token budget.

        Args:
            query: The raw student query.
            top_k: Override the default ``config.retrieval.top_k``.
            filter: Optional metadata filter for semantic search.
            transform_strategy: Override the default transform strategy.

        Returns:
            A list of LangChain ``Document`` instances ready for the LLM.

        Raises:
            RetrievalError: If any stage of the pipeline fails.
        """
        ...

    def get_retriever(self):
        """Return the full retrieval chain as a LangChain retriever.

        Useful for plugging directly into LangChain's ``RetrievalQA``
        or LCEL chains.

        Returns:
            A LangChain retriever composing hybrid search + reranking
            + compression.
        """
        ...

    def retrieve_for_image(
        self,
        image: bytes,
        query: str = "",
        top_k: int | None = None,
    ) -> List[Document]:
        """Retrieve results using an image embedding.

        Args:
            image: Raw image bytes.
            query: Optional accompanying text query.
            top_k: Maximum number of results.

        Returns:
            A list of LangChain ``Document`` ranked by similarity.

        Raises:
            RetrievalError: If retrieval fails.
        """
        ...

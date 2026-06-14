"""Embedding provider — wraps LangChain's Embeddings interface.

Supports multiple backends via LangChain:
    - ``GoogleGenerativeAIEmbeddings`` (Google text-embedding-004)
    - ``HuggingFaceEmbeddings`` (local Sentence-Transformers / CLIP)
    - ``OpenAIEmbeddings`` (OpenAI ada-002 / text-embedding-3)

The provider is selected via ``config.embedding.provider``.
"""

from __future__ import annotations

from typing import List

from langchain_core.embeddings import Embeddings

from content.core.config import Config


class EmbeddingProvider:
    """Factory + wrapper for LangChain Embeddings.

    Creates the appropriate LangChain ``Embeddings`` instance based on
    ``config.embedding.provider`` and exposes a unified interface.

    Supported providers:
        - ``"google"`` → ``GoogleGenerativeAIEmbeddings``
        - ``"openai"`` → ``OpenAIEmbeddings``
        - ``"huggingface"`` → ``HuggingFaceEmbeddings``

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the embedding provider from config.

        Args:
            config: The application configuration singleton.

        Raises:
            EmbeddingError: If the provider cannot be initialised.
        """
        ...

    def get_embeddings(self) -> Embeddings:
        """Return the underlying LangChain ``Embeddings`` instance.

        This is the object to pass directly to LangChain vector stores
        (e.g. ``Chroma.from_documents(docs, embedding=provider.get_embeddings())``).

        Returns:
            A LangChain ``Embeddings`` instance.
        """
        ...

    def embed_text(self, text: str) -> List[float]:
        """Embed a single text string.

        Args:
            text: The input text to embed.

        Returns:
            A dense float vector.

        Raises:
            EmbeddingError: If embedding fails.
        """
        ...

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embed a batch of text strings.

        Uses LangChain's ``embed_documents()`` for batch efficiency.

        Args:
            texts: List of text strings to embed.

        Returns:
            A list of dense vectors, one per input text.

        Raises:
            EmbeddingError: If embedding fails.
        """
        ...

    def embed_query(self, query: str) -> List[float]:
        """Embed a query string (may differ from document embedding).

        Uses LangChain's ``embed_query()`` which some providers
        optimise differently from ``embed_documents()``.

        Args:
            query: The query text.

        Returns:
            A dense float vector.

        Raises:
            EmbeddingError: If embedding fails.
        """
        ...

"""Gemini Embedding provider — wraps Google's ``text-embedding-004``
(also known as ``gemini-embedding-002``) via LangChain.

Runs **in parallel** with the existing :class:`EmbeddingProvider`
(CLIP / HuggingFace / OpenAI) to enable dual-embedding strategies
such as:
    - Ensemble retrieval with heterogeneous embeddings.
    - A/B comparison between CLIP-based and Gemini-based vectors.
    - Late-fusion of multiple embedding spaces.

Uses ``langchain-google-genai``'s ``GoogleGenerativeAIEmbeddings``
under the hood with model ``models/text-embedding-004``.

Configuration keys (via ``config.yaml``)::

    gemini_embedding:
        model_name: "models/text-embedding-004"
        task_type: "RETRIEVAL_DOCUMENT"  # or RETRIEVAL_QUERY, etc.
        api_key: "${GOOGLE_API_KEY}"
        dimensions: 768  # optional output dimensionality
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from langchain_core.embeddings import Embeddings

from content.core.config import Config


class TaskType(str, Enum):
    """Gemini embedding task types that optimise the embedding for
    specific downstream use cases.

    See: https://ai.google.dev/gemini-api/docs/embeddings#task-types
    """

    RETRIEVAL_DOCUMENT = "RETRIEVAL_DOCUMENT"
    RETRIEVAL_QUERY = "RETRIEVAL_QUERY"
    SEMANTIC_SIMILARITY = "SEMANTIC_SIMILARITY"
    CLASSIFICATION = "CLASSIFICATION"
    CLUSTERING = "CLUSTERING"
    QUESTION_ANSWERING = "QUESTION_ANSWERING"
    FACT_VERIFICATION = "FACT_VERIFICATION"


class GeminiEmbeddingProvider:
    """Dedicated embedding provider for Google's Gemini Embedding model.

    Wraps ``GoogleGenerativeAIEmbeddings`` with model
    ``models/text-embedding-004`` and exposes a unified interface
    that mirrors :class:`EmbeddingProvider` for easy interchangeability.

    Supports Gemini-specific features:
        - **Task-type aware embeddings**: different task types yield
          embeddings optimised for document retrieval, query retrieval,
          semantic similarity, classification, etc.
        - **Output dimensionality control**: truncate vectors to a
          smaller size (e.g. 256) for storage efficiency.
        - **Title-enhanced embeddings**: optionally include document
          titles for improved retrieval quality.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the Gemini embedding provider from config.

        Reads ``config.gemini_embedding.*`` to set model name, API key,
        default task type, and optional output dimensionality.

        Args:
            config: The application configuration singleton.

        Raises:
            EmbeddingError: If the Gemini embedding model cannot be
                initialised (e.g. invalid API key, network error).
        """
        ...

    def get_embeddings(
        self,
        task_type: Optional[TaskType] = None,
    ) -> Embeddings:
        """Return the underlying LangChain ``Embeddings`` instance.

        Optionally override the task type for this specific usage.
        This object can be passed directly to LangChain vector stores::

            vectorstore = Chroma.from_documents(
                docs,
                embedding=gemini_provider.get_embeddings(
                    task_type=TaskType.RETRIEVAL_DOCUMENT,
                ),
            )

        Args:
            task_type: Override the default task type for this instance.
                If ``None``, uses the default from config.

        Returns:
            A LangChain ``Embeddings`` instance configured for Gemini.
        """
        ...

    def embed_documents(
        self,
        texts: List[str],
        *,
        task_type: TaskType = TaskType.RETRIEVAL_DOCUMENT,
        titles: Optional[List[str]] = None,
    ) -> List[List[float]]:
        """Embed a batch of documents with Gemini-specific options.

        Uses ``RETRIEVAL_DOCUMENT`` task type by default, which
        optimises embeddings for being *searched against* by queries.

        Args:
            texts: List of document text strings to embed.
            task_type: The Gemini task type hint. Defaults to
                ``RETRIEVAL_DOCUMENT``.
            titles: Optional list of document titles (one per text).
                Gemini can use titles to improve embedding quality.

        Returns:
            A list of dense float vectors, one per input text.

        Raises:
            EmbeddingError: If the Gemini API call fails.
            ValueError: If ``titles`` is provided but its length does
                not match ``texts``.
        """
        ...

    def embed_query(
        self,
        query: str,
        *,
        task_type: TaskType = TaskType.RETRIEVAL_QUERY,
    ) -> List[float]:
        """Embed a single query string optimised for retrieval.

        Uses ``RETRIEVAL_QUERY`` task type by default, which
        optimises the embedding for *finding relevant documents*.

        Args:
            query: The query text to embed.
            task_type: The Gemini task type hint. Defaults to
                ``RETRIEVAL_QUERY``.

        Returns:
            A dense float vector.

        Raises:
            EmbeddingError: If the Gemini API call fails.
        """
        ...

    def embed_text(
        self,
        text: str,
        *,
        task_type: Optional[TaskType] = None,
    ) -> List[float]:
        """Embed a single text string with an optional task type.

        A convenience method for embedding a single piece of text.
        If no ``task_type`` is specified, uses the provider's default.

        Args:
            text: The input text to embed.
            task_type: Optional Gemini task type hint. If ``None``,
                uses the default from config.

        Returns:
            A dense float vector.

        Raises:
            EmbeddingError: If the Gemini API call fails.
        """
        ...

    def embed_with_dimension(
        self,
        texts: List[str],
        *,
        output_dimensionality: int,
        task_type: TaskType = TaskType.RETRIEVAL_DOCUMENT,
    ) -> List[List[float]]:
        """Embed texts with a specific output dimensionality.

        Gemini supports Matryoshka Representation Learning (MRL),
        allowing truncation of the output vector to a smaller size
        while retaining most of the semantic information. Useful for
        reducing storage costs or improving search speed.

        Args:
            texts: List of text strings to embed.
            output_dimensionality: The desired vector dimension
                (e.g. 256, 512). Must be ≤ the model's native
                dimension (768 for ``text-embedding-004``).
            task_type: The Gemini task type hint.

        Returns:
            A list of truncated dense vectors.

        Raises:
            EmbeddingError: If the Gemini API call fails.
            ValueError: If ``output_dimensionality`` exceeds the
                model's native dimension.
        """
        ...

    def similarity(
        self,
        text_a: str,
        text_b: str,
    ) -> float:
        """Compute cosine similarity between two texts.

        Embeds both texts with ``SEMANTIC_SIMILARITY`` task type
        and returns the cosine similarity score.

        Args:
            text_a: First text to compare.
            text_b: Second text to compare.

        Returns:
            A float in ``[-1.0, 1.0]`` representing cosine similarity.

        Raises:
            EmbeddingError: If embedding fails.
        """
        ...

    def get_model_info(self) -> Dict[str, object]:
        """Return metadata about the configured Gemini embedding model.

        Returns:
            A dictionary containing:
                - ``model_name``: The model identifier.
                - ``dimensions``: The configured output dimensionality.
                - ``default_task_type``: The default task type.
                - ``provider``: Always ``"google"``.
        """
        ...

"""LLM-powered metadata generation for document chunks.

Uses LangChain's ``ChatGoogleGenerativeAI`` with structured output
(via ``with_structured_output``) to auto-generate :class:`ChunkMetadata`
for each chunk, and to produce whole-document summaries.
"""

from __future__ import annotations

from typing import List

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from content.core.config import Config
from content.ingestion.models import ChunkMetadata


class LLMMetadataGenerator:
    """Generates structured metadata for each chunk using Gemini via LangChain.

    Uses ``ChatGoogleGenerativeAI.with_structured_output(ChunkMetadata)``
    to guarantee well-typed metadata responses.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the LLM and prompt template.

        Creates a ``ChatGoogleGenerativeAI`` instance and a
        ``ChatPromptTemplate`` that instructs the model to extract
        structured metadata from chunk content.

        Args:
            config: The application configuration singleton.
        """
        ...

    def generate(self, chunk: Document) -> ChunkMetadata:
        """Generate structured metadata for a single chunk.

        Sends the chunk text to Gemini via LangChain's structured output
        and returns a validated :class:`ChunkMetadata`.

        Args:
            chunk: The LangChain ``Document`` to annotate.

        Returns:
            A :class:`ChunkMetadata` with fields populated:
            ``subject``, ``skills``, ``difficulty_level``,
            ``bloom_level``, ``language``, ``has_image``, ``keywords``.

        Raises:
            MetadataGenerationError: If the LLM call fails or the
                response cannot be parsed.
        """
        ...

    def generate_batch(self, chunks: List[Document]) -> List[ChunkMetadata]:
        """Generate metadata for multiple chunks using LangChain batch.

        Uses ``chain.batch()`` for efficient parallel processing.

        Args:
            chunks: List of LangChain ``Document`` instances to annotate.

        Returns:
            A list of :class:`ChunkMetadata`, one per input chunk.

        Raises:
            MetadataGenerationError: If any LLM call fails.
        """
        ...

    def generate_document_summary(self, chunks: List[Document]) -> str:
        """Generate a concise summary of an entire document from its chunks.

        Uses LangChain's ``load_summarize_chain`` (stuff or map-reduce)
        to produce a summary.

        Args:
            chunks: All chunks belonging to a single document.

        Returns:
            A plain-text summary string.

        Raises:
            MetadataGenerationError: If the LLM call fails.
        """
        ...

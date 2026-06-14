"""Chunking strategies using LangChain text splitters.

Provides two strategies:

* :class:`HeuristicChunker` — wraps LangChain's
  ``MarkdownHeaderTextSplitter`` and ``RecursiveCharacterTextSplitter``.
* :class:`ParentChildChunker` — uses LangChain's
  ``ParentDocumentRetriever`` pattern with two splitter levels.
"""

from __future__ import annotations

from typing import List, Tuple

from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

from content.core.config import Config


class HeuristicChunker:
    """Chunks documents using LangChain text splitters.

    First attempts structural splitting via
    ``MarkdownHeaderTextSplitter`` (for Markdown / heading-based content).
    Falls back to ``RecursiveCharacterTextSplitter`` for unstructured text.

    Chunk size and overlap are controlled by ``config.ingestion.chunk_size``
    and ``config.ingestion.chunk_overlap``.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the chunker with LangChain splitters.

        Creates both a ``MarkdownHeaderTextSplitter`` (for heading-aware
        splitting) and a ``RecursiveCharacterTextSplitter`` (for fallback
        size-based splitting).

        Args:
            config: The application configuration singleton.
        """
        ...

    def chunk(self, documents: List[Document]) -> List[Document]:
        """Split documents into chunks.

        Applies heading-aware splitting first.  If a document has no
        headings, falls back to recursive character splitting.

        Args:
            documents: LangChain ``Document`` instances to chunk.

        Returns:
            A flat list of chunked ``Document`` instances with metadata
            preserved (``source``, ``section_title``, etc.).

        Raises:
            ChunkingError: If splitting fails.
        """
        ...

    def _split_markdown(self, document: Document) -> List[Document]:
        """Split a Markdown document by heading hierarchy.

        Args:
            document: A single LangChain ``Document``.

        Returns:
            Chunked documents with heading metadata attached.
        """
        ...

    def _split_recursive(self, document: Document) -> List[Document]:
        """Split a document using ``RecursiveCharacterTextSplitter``.

        Args:
            document: A single LangChain ``Document``.

        Returns:
            Chunked documents.
        """
        ...


class ParentChildChunker:
    """Creates parent and child chunks for small-to-big retrieval.

    Uses two ``RecursiveCharacterTextSplitter`` instances:
        - **Parent splitter**: large chunks (``config.ingestion.parent_chunk_size``)
        - **Child splitter**: small chunks (``config.ingestion.chunk_size``)

    Retrieval matches against children; the parent context is returned
    to the LLM for a broader understanding.

    This pattern integrates with LangChain's ``ParentDocumentRetriever``.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise with parent and child splitters.

        Args:
            config: The application configuration singleton.
        """
        ...

    def chunk(self, documents: List[Document]) -> List[Tuple[Document, List[Document]]]:
        """Split documents into (parent, [children]) tuples.

        Each parent ``Document`` is a large chunk.  Its children are
        smaller sub-chunks.  Child metadata includes a
        ``parent_doc_id`` reference.

        Args:
            documents: LangChain ``Document`` instances to chunk.

        Returns:
            A list of ``(parent_doc, [child_docs])`` tuples.

        Raises:
            ChunkingError: If splitting fails.
        """
        ...

    def get_parent_splitter(self) -> RecursiveCharacterTextSplitter:
        """Return the parent-level text splitter.

        Returns:
            The parent ``RecursiveCharacterTextSplitter`` instance.
        """
        ...

    def get_child_splitter(self) -> RecursiveCharacterTextSplitter:
        """Return the child-level text splitter.

        Returns:
            The child ``RecursiveCharacterTextSplitter`` instance.
        """
        ...

"""Ingestion pipeline — orchestrates document loading, chunking,
metadata enrichment, embedding, and vector-store upsert.

Uses LangChain components throughout:
    - ``document_loaders`` for file parsing
    - ``text_splitters`` for chunking
    - ``ChatGoogleGenerativeAI`` for metadata generation
    - ``GoogleGenerativeAIEmbeddings`` for embedding
    - LangChain ``VectorStore`` for storage
"""

from __future__ import annotations

from typing import List, Optional

from langchain_core.documents import Document

from content.core.config import Config


class IngestionPipeline:
    """End-to-end pipeline: file → chunks → embeddings → vector DB.

    Wires together LangChain-based components:
        - :class:`DocumentLoader` (wraps LangChain loaders)
        - :class:`HeuristicChunker` (wraps LangChain text splitters)
        - :class:`LLMMetadataGenerator` (uses ``ChatGoogleGenerativeAI``)
        - LangChain ``Embeddings`` for vectorisation
        - LangChain ``VectorStore`` for storage

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise all sub-components from config.

        Args:
            config: The application configuration singleton.
        """
        ...

    def ingest_file(self, file_path: str) -> List[Document]:
        """Ingest a single file into the LangChain vector store.

        Steps:
            1. Load the document via LangChain loader.
            2. Chunk via LangChain text splitter.
            3. Generate metadata for each chunk via LLM.
            4. Add chunks to the LangChain ``VectorStore`` (embedding
               is handled automatically by the store).

        Args:
            file_path: Path to the file to ingest.

        Returns:
            The list of LangChain ``Document`` chunks that were stored.

        Raises:
            DocumentLoadError: If the file cannot be loaded.
            ChunkingError: If chunking fails.
            EmbeddingError: If embedding fails.
            VectorDBUpsertError: If the store upsert fails.
        """
        ...

    def ingest_directory(self, dir_path: str, recursive: bool = True) -> int:
        """Ingest all supported files from a directory.

        Args:
            dir_path: Path to the directory.
            recursive: If ``True``, scan subdirectories.

        Returns:
            The total number of chunks ingested.

        Raises:
            FileNotFoundError: If the directory does not exist.
        """
        ...

    def _enrich_metadata(self, chunks: List[Document]) -> List[Document]:
        """Enrich each chunk's metadata using the LLM metadata generator.

        Attaches ``subject``, ``skills``, ``difficulty_level``,
        ``bloom_level``, etc. to each ``Document.metadata``.

        Args:
            chunks: Chunks to enrich.

        Returns:
            The same chunks with enriched metadata.
        """
        ...

    def delete_document(self, document_id: str) -> None:
        """Remove all chunks for a document from the vector store.

        Args:
            document_id: The document whose chunks should be deleted.

        Raises:
            VectorDBQueryError: If the deletion fails.
        """
        ...

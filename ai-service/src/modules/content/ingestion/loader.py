"""Document loader — wraps LangChain document loaders to read files from
disk and convert them to LangChain :class:`Document` objects.

Supports PDF, Markdown, DOCX, and plain-text formats via:
    - ``langchain_community.document_loaders.PyPDFLoader``
    - ``langchain_community.document_loaders.UnstructuredMarkdownLoader``
    - ``langchain_community.document_loaders.Docx2txtLoader``
    - ``langchain_community.document_loaders.TextLoader``
"""

from __future__ import annotations

from typing import List

from langchain_community.document_loaders import (
    Docx2txtLoader,
    DirectoryLoader,
    PyPDFLoader,
    TextLoader,
    UnstructuredMarkdownLoader,
)
from langchain_core.documents import Document

from content.core.config import Config


class DocumentLoader:
    """Loads raw documents from the filesystem using LangChain loaders.

    Delegates parsing to LangChain's format-specific document loaders
    and returns standard LangChain ``Document`` objects.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the loader with config-driven settings.

        Args:
            config: The application configuration singleton.
        """
        ...

    def load(self, file_path: str) -> List[Document]:
        """Load a single file and return LangChain Documents.

        Detects the format from the file extension and delegates to the
        appropriate LangChain loader.  PDF files produce one ``Document``
        per page; other formats produce a single ``Document``.

        Args:
            file_path: Absolute or relative path to the source file.

        Returns:
            A list of LangChain ``Document`` instances (one per page for PDF).

        Raises:
            FileNotFoundError: If *file_path* does not exist.
            UnsupportedFormatError: If the file extension is not supported.
            DocumentLoadError: If parsing fails.
        """
        ...

    def load_directory(self, dir_path: str, recursive: bool = True) -> List[Document]:
        """Load all supported documents from a directory.

        Uses ``langchain_community.document_loaders.DirectoryLoader`` to
        scan the directory for supported file types.

        Args:
            dir_path: Path to the directory to scan.
            recursive: If ``True``, scan subdirectories as well.

        Returns:
            A list of LangChain ``Document`` instances.

        Raises:
            FileNotFoundError: If *dir_path* does not exist.
        """
        ...

    def _get_loader(self, file_path: str):
        """Return the appropriate LangChain loader for the given file.

        Args:
            file_path: Path to the file.

        Returns:
            A LangChain ``BaseLoader`` instance.

        Raises:
            UnsupportedFormatError: If the file type is not supported.
        """
        ...

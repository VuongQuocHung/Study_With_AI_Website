"""Query transformation strategies using LangChain.

Uses LangChain prompt templates and ``ChatGoogleGenerativeAI`` to
implement:

* **Decompose** — ``MultiQueryRetriever`` pattern
* **HyDE** — Hypothetical Document Embedding via LLM
* **Step-back** — Abstract query generalisation
"""

from __future__ import annotations

from typing import List

from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

from content.core.config import Config


class QueryTransformer:
    """Transforms a raw student query into enriched sub-queries.

    Uses LangChain's ``ChatGoogleGenerativeAI`` with task-specific
    prompt templates for each strategy.  Integrates with LangChain's
    ``MultiQueryRetriever`` pattern.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise the LLM and prompt templates for each strategy.

        Creates a ``ChatGoogleGenerativeAI`` instance and
        ``ChatPromptTemplate`` instances for decompose, HyDE, and
        step-back transformations.

        Args:
            config: The application configuration singleton.
        """
        ...

    def decompose(self, query: str) -> List[str]:
        """Break a complex question into atomic sub-questions via LLM.

        Uses a LangChain chain: ``prompt | llm | output_parser``.

        Args:
            query: The original student query.

        Returns:
            A list of atomic sub-questions.

        Raises:
            QueryTransformError: If the LLM call fails.
        """
        ...

    def hyde(self, query: str) -> str:
        """Hypothetical Document Embedding.

        Uses LangChain to generate a hypothetical answer, which is then
        embedded instead of the raw query for better retrieval.

        Args:
            query: The original student query.

        Returns:
            A hypothetical answer text to embed.

        Raises:
            QueryTransformError: If the LLM call fails.
        """
        ...

    def step_back(self, query: str) -> str:
        """Generate a more abstract / general version of the query.

        Args:
            query: The original student query.

        Returns:
            A generalised query string.

        Raises:
            QueryTransformError: If the LLM call fails.
        """
        ...

    def transform(self, query: str, strategy: str = "decompose") -> List[str]:
        """Dispatcher — run the chosen strategy and return query strings.

        Args:
            query: The original student query.
            strategy: One of ``"decompose"``, ``"hyde"``, ``"step_back"``.

        Returns:
            A list of transformed query strings (length ≥ 1).

        Raises:
            QueryTransformError: If the strategy is unknown or fails.
        """
        ...

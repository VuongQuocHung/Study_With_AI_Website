"""Gemini LLM client — singleton wrapper using LangChain's
``ChatGoogleGenerativeAI`` from ``langchain_google_genai``.

Provides both standard and streaming generation, plus structured
JSON output via LangChain's ``with_structured_output()``.
"""

from __future__ import annotations

import threading
from typing import Iterator, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from content.core.config import Config


class GeminiClient:
    """Singleton wrapper around Gemini via LangChain.

    Uses ``ChatGoogleGenerativeAI`` for all LLM operations.  Supports
    standard invoke, streaming, and structured JSON output.

    Usage::

        client = GeminiClient(config)
        answer = client.generate("Explain Newton's first law.")

    Args:
        config: The application configuration singleton.
    """

    _instance: Optional[GeminiClient] = None
    _lock: threading.Lock = threading.Lock()

    def __new__(cls, config: Config) -> GeminiClient:
        """Return the singleton instance, creating it on first call.

        Args:
            config: The application configuration singleton.

        Returns:
            GeminiClient: The singleton LLM client.
        """
        ...

    def __init__(self, config: Config) -> None:
        """Create the ``ChatGoogleGenerativeAI`` instance.

        Args:
            config: The application configuration singleton.

        Raises:
            LLMGenerationError: If the SDK cannot be initialised.
        """
        ...

    def get_llm(self) -> ChatGoogleGenerativeAI:
        """Return the underlying LangChain ``ChatGoogleGenerativeAI``.

        Use this to plug directly into LangChain chains / LCEL.

        Returns:
            The ``ChatGoogleGenerativeAI`` instance.
        """
        ...

    def generate(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        system_prompt: str | None = None,
    ) -> str:
        """Generate a complete response using ``llm.invoke()``.

        Args:
            prompt: The input prompt string.
            temperature: Sampling temperature (0.0–2.0).
            max_tokens: Maximum tokens in the response.
            system_prompt: Optional system message.

        Returns:
            The generated text.

        Raises:
            LLMGenerationError: If the API call fails.
        """
        ...

    def generate_stream(
        self,
        prompt: str,
        temperature: float = 0.7,
        max_tokens: int = 2048,
    ) -> Iterator[str]:
        """Stream a response using ``llm.stream()``.

        Args:
            prompt: The input prompt string.
            temperature: Sampling temperature.
            max_tokens: Maximum tokens.

        Yields:
            Text chunks as they arrive from the API.

        Raises:
            LLMGenerationError: If the API call fails.
        """
        ...

    def generate_json(
        self,
        prompt: str,
        schema: type | None = None,
        temperature: float = 0.3,
    ) -> dict:
        """Generate structured JSON output.

        Uses ``llm.with_structured_output(schema)`` if a Pydantic model
        is provided, otherwise appends JSON instructions to the prompt.

        Args:
            prompt: The input prompt.
            schema: Optional Pydantic model class for structured output.
            temperature: Sampling temperature.

        Returns:
            A parsed JSON dictionary (or Pydantic model instance).

        Raises:
            LLMGenerationError: If generation or parsing fails.
        """
        ...

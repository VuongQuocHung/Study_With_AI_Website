"""Prompt builder — uses LangChain prompt templates to construct
LLM prompts with retrieved context and student profile data.

Uses ``ChatPromptTemplate``, ``SystemMessagePromptTemplate``, and
``HumanMessagePromptTemplate`` for structured prompt composition.
"""

from __future__ import annotations

from typing import List, Optional

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate

from content.core.config import Config


class PromptBuilder:
    """Builds structured prompts using LangChain ``ChatPromptTemplate``.

    Each prompt type (QA, study notes, flashcards, quiz) has a
    pre-defined template with placeholders for context, query, and
    student profile information.

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise prompt templates.

        Args:
            config: The application configuration singleton.
        """
        ...

    def build_qa_prompt(
        self,
        query: str,
        context: List[Document],
        student_level: str = "intermediate",
        weak_topics: Optional[List[str]] = None,
    ) -> ChatPromptTemplate:
        """Build a QA prompt template with injected context.

        The prompt instructs the LLM to:
            1. Answer based **only** on the provided context.
            2. Cite source chunks by ID.
            3. Adapt the explanation to the student's level.

        Args:
            query: The student's question.
            context: Retrieved LangChain ``Document`` instances.
            student_level: Student ability level.
            weak_topics: Topics the student struggles with.

        Returns:
            A ``ChatPromptTemplate`` ready for LangChain chain invocation.

        Raises:
            PromptBuildError: If the prompt cannot be constructed.
        """
        ...

    def build_study_notes_prompt(
        self,
        topic: str,
        context: List[Document],
        student_level: str = "intermediate",
    ) -> ChatPromptTemplate:
        """Build a prompt for generating adaptive study notes.

        Args:
            topic: The topic to generate notes for.
            context: Retrieved documents.
            student_level: Student ability level.

        Returns:
            A ``ChatPromptTemplate``.
        """
        ...

    def build_flashcard_prompt(
        self,
        topic: str,
        context: List[Document],
        n_cards: int = 10,
    ) -> ChatPromptTemplate:
        """Build a prompt for generating flashcards.

        Args:
            topic: Flashcard topic.
            context: Retrieved documents.
            n_cards: Number of flashcards.

        Returns:
            A ``ChatPromptTemplate``.
        """
        ...

    def build_quiz_prompt(
        self,
        topic: str,
        context: List[Document],
        n_questions: int = 10,
        bloom_distribution: Optional[dict[str, int]] = None,
    ) -> ChatPromptTemplate:
        """Build a prompt for generating quiz questions.

        Args:
            topic: Quiz topic.
            context: Retrieved documents.
            n_questions: Total number of questions.
            bloom_distribution: Bloom level → question count.

        Returns:
            A ``ChatPromptTemplate``.
        """
        ...

    def _format_context(self, context: List[Document]) -> str:
        """Format documents as a numbered context block for prompts.

        Args:
            context: LangChain ``Document`` instances to format.

        Returns:
            A formatted string with source IDs and content.
        """
        ...

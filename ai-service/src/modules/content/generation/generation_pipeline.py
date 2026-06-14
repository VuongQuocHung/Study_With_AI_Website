"""Generation pipeline — orchestrates prompt building, LLM generation,
hallucination checking, and citation tracking using LangChain.

Uses LangChain Expression Language (LCEL) to compose:
    ``prompt | llm | output_parser``
"""

from __future__ import annotations

from typing import List, Optional

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser

from content.core.config import Config
from content.generation.models import RAGResponse


class GenerationPipeline:
    """End-to-end generation using LangChain LCEL chains.

    Wires together:
        - :class:`PromptBuilder` (``ChatPromptTemplate``)
        - :class:`GeminiClient` (``ChatGoogleGenerativeAI``)
        - :class:`HallucinationChecker`
        - :class:`CitationTracker`

    All chains are composed via LCEL (``prompt | llm | parser``).

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise all generation sub-components and LCEL chains.

        Args:
            config: The application configuration singleton.
        """
        ...

    def generate_answer(
        self,
        query: str,
        context: List[Document],
        student_level: str = "intermediate",
        weak_topics: Optional[List[str]] = None,
    ) -> RAGResponse:
        """Generate a RAG answer using an LCEL chain.

        Chain: ``qa_prompt | gemini | StrOutputParser``

        Steps:
            1. Build the QA prompt with context and student profile.
            2. Invoke the LCEL chain.
            3. Run the hallucination checker.
            4. Extract citations from the answer.
            5. Return a :class:`RAGResponse`.

        Args:
            query: The student's question.
            context: Retrieved and compressed LangChain ``Document`` instances.
            student_level: Student ability level.
            weak_topics: Topics the student struggles with.

        Returns:
            A :class:`RAGResponse` with answer, citations, and confidence.

        Raises:
            LLMGenerationError: If generation fails.
        """
        ...

    def generate_study_notes(
        self,
        topic: str,
        context: List[Document],
        student_level: str = "intermediate",
    ) -> str:
        """Generate adaptive study notes via LCEL chain.

        Args:
            topic: The topic to generate notes for.
            context: Retrieved documents.
            student_level: Student ability level.

        Returns:
            Formatted study notes as a string.

        Raises:
            LLMGenerationError: If generation fails.
        """
        ...

    def generate_flashcards_raw(
        self,
        topic: str,
        context: List[Document],
        n_cards: int = 10,
    ) -> List[dict]:
        """Generate flashcard data via LCEL chain with JSON output.

        Args:
            topic: Flashcard topic.
            context: Retrieved documents.
            n_cards: Number of flashcards.

        Returns:
            A list of flashcard dictionaries.

        Raises:
            LLMGenerationError: If generation fails.
        """
        ...

    def generate_quiz_raw(
        self,
        topic: str,
        context: List[Document],
        n_questions: int = 10,
        bloom_distribution: Optional[dict[str, int]] = None,
    ) -> dict:
        """Generate quiz data via LCEL chain with JSON output.

        Args:
            topic: Quiz topic.
            context: Retrieved documents.
            n_questions: Number of questions.
            bloom_distribution: Bloom level → question count.

        Returns:
            A dictionary representing the quiz structure.

        Raises:
            LLMGenerationError: If generation fails.
        """
        ...

    def get_rag_chain(self):
        """Return the full RAG chain (retriever | prompt | llm | parser).

        Useful for direct LCEL usage outside the pipeline.

        Returns:
            A LangChain ``RunnableSequence``.
        """
        ...

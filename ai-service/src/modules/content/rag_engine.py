"""RAG Engine — top-level facade wiring all LangChain-based subsystems.

Provides a single entry point for document ingestion, question answering,
study content generation, and student assessment.  Internally composes
LangChain components (loaders, splitters, embeddings, vector stores,
retrievers, LLM chains).
"""

from __future__ import annotations

from typing import List, Optional

from content.core.config import Config
from content.generation.models import RAGResponse
from content.output.models import StudyPackage
from content.student.models import AssessmentResult


class RAGEngine:
    """Top-level facade for the adaptive learning RAG system.

    Wires together LangChain-based components:
        - :class:`IngestionPipeline` (LangChain loaders + splitters + vector store)
        - :class:`RetrievalPipeline` (``EnsembleRetriever`` + reranker + compressor)
        - :class:`GenerationPipeline` (LCEL chains: ``prompt | llm | parser``)
        - :class:`StudentProfile` (learning state)
        - :class:`StudyContentGenerator`, :class:`FlashcardGenerator`,
          :class:`QuizGenerator` (output generation)

    Usage::

        engine = RAGEngine(config)
        engine.ingest_document("curriculum/calculus.pdf")
        response = engine.answer_question("stu_001", "What is a derivative?")
        package = engine.generate_study_content("stu_001", "derivatives")

    Args:
        config: The application configuration singleton.
    """

    def __init__(self, config: Config) -> None:
        """Initialise all LangChain sub-pipelines and services.

        Args:
            config: The application configuration singleton.
        """
        ...

    def ingest_document(self, file_path: str) -> None:
        """Ingest a document into the LangChain vector store.

        Uses LangChain loaders → splitters → vector store pipeline.

        Args:
            file_path: Path to the document file.

        Raises:
            DocumentLoadError: If the file cannot be loaded.
            ChunkingError: If chunking fails.
            EmbeddingError: If embedding fails.
            VectorDBUpsertError: If the store upsert fails.
        """
        ...

    def ingest_directory(self, dir_path: str, recursive: bool = True) -> int:
        """Ingest all supported documents from a directory.

        Args:
            dir_path: Path to the directory.
            recursive: If ``True``, scan subdirectories.

        Returns:
            The total number of chunks ingested.

        Raises:
            FileNotFoundError: If the directory does not exist.
        """
        ...

    def answer_question(
        self,
        student_id: str,
        question: str,
        image: Optional[bytes] = None,
    ) -> RAGResponse:
        """Answer a student's question using the LangChain RAG pipeline.

        Internally runs:
            1. Load student profile.
            2. Retrieve via ``EnsembleRetriever`` + reranker + compressor.
            3. Generate via LCEL chain (``prompt | llm | parser``).
            4. Verify with hallucination checker.
            5. Extract citations.

        Args:
            student_id: The student's unique identifier.
            question: The student's question.
            image: Optional image bytes for multimodal queries.

        Returns:
            A :class:`RAGResponse` with answer, citations, and confidence.

        Raises:
            StudentNotFoundError: If the student profile does not exist.
            RetrievalError: If retrieval fails.
            LLMGenerationError: If generation fails.
        """
        ...

    def generate_study_content(
        self,
        student_id: str,
        topic: str,
    ) -> StudyPackage:
        """Generate a complete study package for a student on a topic.

        Returns adaptive study notes, flashcards, a quiz, and a
        spaced-repetition schedule — all tailored to the student's level.

        Args:
            student_id: The student's unique identifier.
            topic: The topic to study.

        Returns:
            A :class:`StudyPackage` containing study notes, flashcards,
            quiz, and review sessions.

        Raises:
            StudentNotFoundError: If the student profile does not exist.
            ContentGenerationError: If content generation fails.
        """
        ...

    def evaluate_student(
        self,
        student_id: str,
        exam_answers: List[str],
    ) -> AssessmentResult:
        """Evaluate a student's assessment and update their profile.

        Args:
            student_id: The student's unique identifier.
            exam_answers: The student's submitted answers.

        Returns:
            An :class:`AssessmentResult` with scores and recommendations.

        Raises:
            StudentNotFoundError: If the student profile does not exist.
            AssessmentError: If evaluation fails.
        """
        ...

    def get_student_weak_topics(self, student_id: str) -> List[str]:
        """Retrieve a student's current weak topics.

        Args:
            student_id: The student's unique identifier.

        Returns:
            A list of weak topic names.

        Raises:
            StudentNotFoundError: If the student profile does not exist.
        """
        ...

    def health_check(self) -> dict[str, bool]:
        """Check the health of all external services.

        Returns:
            A dictionary mapping service names to their health status:
            ``{"vectordb": True, "gemini": True, "database": True}``.
        """
        ...

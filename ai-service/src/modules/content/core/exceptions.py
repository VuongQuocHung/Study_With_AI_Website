"""Custom exception hierarchy for the RAG system.

All RAG-specific exceptions inherit from :class:`RAGBaseError` so that
callers can catch a single base class when broad error handling is needed.
"""

from __future__ import annotations


class RAGBaseError(Exception):
    """Base exception for all RAG system errors."""

    ...


# ── Configuration ──────────────────────────────────────────────────────────

class ConfigLoadError(RAGBaseError):
    """Raised when the configuration file cannot be loaded or parsed."""

    ...


class ConfigKeyError(RAGBaseError):
    """Raised when a required configuration key is missing."""

    ...


# ── Ingestion ──────────────────────────────────────────────────────────────

class DocumentLoadError(RAGBaseError):
    """Raised when a document cannot be read from disk or parsed."""

    ...


class UnsupportedFormatError(RAGBaseError):
    """Raised when the document format is not in the supported list."""

    ...


class ChunkingError(RAGBaseError):
    """Raised when a document cannot be chunked."""

    ...


class MetadataGenerationError(RAGBaseError):
    """Raised when LLM metadata generation fails for a chunk."""

    ...


# ── Embedding ──────────────────────────────────────────────────────────────

class EmbeddingError(RAGBaseError):
    """Raised when the embedding model fails to produce vectors."""

    ...


# ── Vector Database ───────────────────────────────────────────────────────

class VectorDBConnectionError(RAGBaseError):
    """Raised when a vector database is unreachable."""

    ...


class VectorDBUpsertError(RAGBaseError):
    """Raised when upserting vectors into the database fails."""

    ...


class VectorDBQueryError(RAGBaseError):
    """Raised when a vector similarity query fails."""

    ...


class UnsupportedVectorDBError(RAGBaseError):
    """Raised when the configured vector DB provider is unknown."""

    ...


# ── Retrieval ──────────────────────────────────────────────────────────────

class RetrievalError(RAGBaseError):
    """Raised when the retrieval pipeline encounters an error."""

    ...


class QueryTransformError(RAGBaseError):
    """Raised when query transformation (HyDE / decompose / step-back) fails."""

    ...


class FusionError(RAGBaseError):
    """Raised when result fusion fails."""

    ...


class RerankError(RAGBaseError):
    """Raised when the cross-encoder reranker fails."""

    ...


# ── Generation ─────────────────────────────────────────────────────────────

class LLMGenerationError(RAGBaseError):
    """Raised when the LLM fails to generate a response."""

    ...


class HallucinationDetectedError(RAGBaseError):
    """Raised when the hallucination checker deems a response unreliable."""

    ...


class PromptBuildError(RAGBaseError):
    """Raised when the prompt builder cannot construct a valid prompt."""

    ...


# ── Student ────────────────────────────────────────────────────────────────

class StudentNotFoundError(RAGBaseError):
    """Raised when a student profile cannot be found by ID."""

    ...


class AssessmentError(RAGBaseError):
    """Raised when assessment evaluation fails."""

    ...


# ── Output ─────────────────────────────────────────────────────────────────

class ContentGenerationError(RAGBaseError):
    """Raised when study content generation fails."""

    ...


class FlashcardExportError(RAGBaseError):
    """Raised when exporting flashcards to a file fails."""

    ...


class QuizGenerationError(RAGBaseError):
    """Raised when quiz generation or evaluation fails."""

    ...

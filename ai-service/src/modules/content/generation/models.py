"""Data-transfer objects for the generation pipeline."""

from __future__ import annotations

from typing import Dict, List, Optional

from pydantic import BaseModel, Field


class RAGResponse(BaseModel):
    """The final response returned by the RAG engine for a question.

    Attributes:
        answer: The generated answer text.
        citations: Mapping from answer sentence indices to source chunk IDs.
        confidence: Overall confidence score (0.0–1.0).
        sources: List of source chunk IDs used.
        hallucination_flag: Whether the hallucination checker flagged this.
    """

    answer: str = Field(..., description="Generated answer text.")
    citations: Dict[int, List[str]] = Field(
        default_factory=dict,
        description="Sentence index → source chunk IDs.",
    )
    confidence: float = Field(0.0, description="Confidence score 0–1.")
    sources: List[str] = Field(
        default_factory=list, description="Source chunk IDs."
    )
    hallucination_flag: bool = Field(
        False, description="Whether hallucination was detected."
    )

"""Data-transfer objects shared across vector database implementations."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class MetadataFilter(BaseModel):
    """Declarative metadata filter for vector DB queries.

    Attributes:
        field: The metadata field name to filter on (e.g. ``"subject"``).
        operator: Comparison operator (``"eq"``, ``"ne"``, ``"in"``,
            ``"gt"``, ``"gte"``, ``"lt"``, ``"lte"``).
        value: The value to compare against.
    """

    field: str = Field(..., description="Metadata field name.")
    operator: str = Field("eq", description="Comparison operator.")
    value: Any = Field(..., description="Filter value.")


class SearchResult(BaseModel):
    """A single result returned from a vector similarity search.

    Attributes:
        chunk_id: ID of the matched chunk.
        document_id: ID of the source document.
        content: Text content of the matched chunk.
        score: Similarity score (higher is better).
        metadata: Metadata attached to the chunk.
        embedding: The stored embedding vector (optional, only when requested).
    """

    chunk_id: str = Field(..., description="Matched chunk ID.")
    document_id: str = Field("", description="Source document ID.")
    content: str = Field("", description="Chunk text content.")
    score: float = Field(0.0, description="Similarity score.")
    metadata: Dict[str, Any] = Field(
        default_factory=dict, description="Chunk metadata."
    )
    embedding: Optional[List[float]] = Field(
        None, description="Stored embedding vector."
    )

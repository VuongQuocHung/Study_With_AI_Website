"""Retrieval backends for the harness.

Two adapters share one interface — `retrieve(query, top_k) -> list[(chunk_id, score)]`:

* ``BM25Retriever``  — loads the frozen production BM25 index and restricts hits
  to child chunks (the labeled retrieval unit). Fully offline, no API key.
* ``RAGRetriever``   — the REAL hybrid+rerank RetrievalPipeline. Requires Qdrant
  and a reranker key; used automatically when that infra is configured.

The production retriever is *hybrid dense+BM25 → RRF → rerank*. When Qdrant/Cohere
are not configured (the common case for a local OpenAI-only run) the harness falls
back to BM25-only, which is a **lower bound** on the deployed system's retrieval —
always record which backend produced a given number.
"""

from __future__ import annotations

from typing import Protocol

from . import common

common.bootstrap()


class Retriever(Protocol):
    name: str

    def retrieve(self, query: str, top_k: int) -> list[tuple[str, float]]:
        """Return ranked (chunk_id, score), best first, length <= top_k."""
        ...


class BM25Retriever:
    """BM25-only retrieval over the frozen index, restricted to child chunks."""

    name = "bm25"

    def __init__(self, child_ids: set[str] | None = None) -> None:
        from src.modules.content.core.config import get_settings
        from src.modules.content.indexing.bm25_index import BM25Index

        settings = get_settings()
        self._index = BM25Index()
        self._index.load(settings.bm25_store_path)
        # Only child chunks are labeled/retrievable units. Parent chunks live in
        # the same pickle; drop them from the ranking so IR metrics line up with
        # the gold labels (which are child ids).
        if child_ids is None:
            corpus = common.load_corpus()
            child_ids = corpus.child_ids
        self._child_ids = child_ids

    def retrieve(self, query: str, top_k: int) -> list[tuple[str, float]]:
        # Over-fetch, then filter to child chunks and truncate to top_k. The
        # over-fetch factor keeps enough child hits after parents are removed.
        raw = self._index.query(query, top_k=top_k * 4)
        out: list[tuple[str, float]] = []
        for r in raw:
            if r.id in self._child_ids:
                out.append((r.id, float(r.score)))
            if len(out) >= top_k:
                break
        return out


class RAGRetriever:
    """The real production RetrievalPipeline (hybrid + rerank).

    Only usable when Qdrant + a reranker are configured; constructing it will
    raise otherwise, and the caller falls back to BM25.
    """

    name = "rag-hybrid-rerank"

    def __init__(self) -> None:
        import asyncio

        from src.modules.content.retrieval.retrieval_pipeline import RetrievalPipeline
        from src.modules.content.student.profile import StudentProfile

        self._pipeline = RetrievalPipeline()
        self._profile = StudentProfile("eval_bot")
        self._asyncio = asyncio

    def retrieve(self, query: str, top_k: int) -> list[tuple[str, float]]:
        results = self._asyncio.run(
            self._pipeline.retrieve_async(query, self._profile, top_k=top_k)
        )
        return [(r.id, float(r.score)) for r in results]


def build_retriever(prefer: str = "auto") -> Retriever:
    """Return a retriever. ``prefer`` = 'auto' | 'rag' | 'bm25'.

    'auto' tries the real hybrid pipeline and falls back to BM25 if the infra
    (Qdrant/reranker) is not available.
    """
    if prefer == "bm25":
        return BM25Retriever()
    if prefer in ("auto", "rag"):
        try:
            return RAGRetriever()
        except Exception as exc:  # noqa: BLE001 - infra not available is expected
            if prefer == "rag":
                raise
            print(f"[retriever] hybrid pipeline unavailable ({type(exc).__name__}); "
                  f"falling back to BM25-only. Reason: {exc}")
    return BM25Retriever()

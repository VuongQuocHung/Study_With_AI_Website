"""Reranker — chấm điểm lại kết quả hybrid search bằng Cohere hoặc Jina API.

Tại sao cần rerank:
    Bi-encoder (Gemini embedding) encode query và chunk RIÊNG LẺ → nhanh
    nhưng kém chính xác. Reranker (cross-encoder) đọc query + chunk CÙNG LÚC
    → cho điểm relevance chính xác hơn nhiều. Chỉ chạy trên top-K candidates
    (sau hybrid search) để giữ latency thấp.

Hỗ trợ hai provider:
    - Cohere: rerank-v3.5 (English + multilingual, miễn phí 1000 req/tháng)
    - Jina: jina-reranker-v2-base-multilingual (multilingual, miễn phí 1M tokens)

Provider được chọn qua RERANKER_PROVIDER trong .env ("cohere" hoặc "jina").
"""

from __future__ import annotations

import asyncio
import logging
import time
from abc import ABC
from dataclasses import replace

import cohere
import httpx

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import SearchResult

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Abstract base — interface chung cho mọi reranker
# ---------------------------------------------------------------------------


class BaseReranker(ABC):
    """Interface chung cho reranker, bất kể provider nào."""

    # def rerank(
    #     self,
    #     query: str,
    #     candidates: list[SearchResult],
    #     top_n: int = 5,
    # ) -> list[SearchResult]:
    #     """Sync rerank cũ. Dùng rerank_async()."""

    async def rerank_async(
        self,
        query: str,
        candidates: list[SearchResult],
        top_n: int = 5,
    ) -> list[SearchResult]:
        """Chấm điểm lại candidates mà không block event loop."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Cohere Reranker
# ---------------------------------------------------------------------------


class CohereReranker(BaseReranker):
    """Rerank bằng Cohere Rerank API (rerank-v3.5).

    Cohere rerank-v3.5 là cross-encoder mạnh, hỗ trợ multilingual,
    miễn phí 1000 requests/tháng trên trial key.

    Attributes:
        _client: cohere.ClientV2 instance.
        _model: Tên model rerank (VD: "rerank-v3.5").
    """

    def __init__(self) -> None:
        """Khởi tạo Cohere client từ API key trong Settings."""
        settings = get_settings()
        self._client = cohere.ClientV2(api_key=settings.cohere_api_key)
        self._model = settings.cohere_rerank_model

        logger.info("CohereReranker initialized | model=%s", self._model)

    # def rerank(
    #     self,
    #     query: str,
    #     candidates: list[SearchResult],
    #     top_n: int = 5,
    # ) -> list[SearchResult]:
    #     """Sync Cohere rerank cũ. Dùng rerank_async()."""

    async def rerank_async(
        self,
        query: str,
        candidates: list[SearchResult],
        top_n: int = 5,
    ) -> list[SearchResult]:
        """Chạy Cohere rerank trong worker thread để không block event loop."""
        if not candidates:
            return []

        documents = [c.content for c in candidates]
        top_n = min(top_n, len(candidates))
        start = time.perf_counter()

        try:
            response = await asyncio.to_thread(
                self._client.rerank,
                model=self._model,
                query=query,
                documents=documents,
                top_n=top_n,
            )
        except Exception as exc:
            logger.error("Cohere async rerank failed | error=%s", exc)
            raise RuntimeError(
                f"Cohere Rerank API call failed: {exc}"
            ) from exc

        reranked: list[SearchResult] = []

        for item in response.results:
            original = candidates[item.index]
            updated = replace(original, score=item.relevance_score)
            reranked.append(updated)

        logger.debug(
            "Cohere async rerank done | candidates=%d | top_n=%d | "
            "top_score=%.4f | latency=%.1fms",
            len(candidates), top_n,
            reranked[0].score if reranked else 0.0,
            (time.perf_counter() - start) * 1000.0,
        )

        return reranked


# ---------------------------------------------------------------------------
# Jina Reranker
# ---------------------------------------------------------------------------

_JINA_RERANK_URL = "https://api.jina.ai/v1/rerank"


class JinaReranker(BaseReranker):
    """Rerank bằng Jina Reranker API (jina-reranker-v2-base-multilingual).

    Jina reranker hỗ trợ multilingual tốt (bao gồm tiếng Việt),
    miễn phí 1M tokens/tháng.

    Attributes:
        _api_key: Jina API key.
        _model: Tên model rerank.
    """

    def __init__(self) -> None:
        """Khởi tạo Jina reranker từ API key trong Settings."""
        settings = get_settings()
        self._api_key = settings.jina_api_key
        self._model = settings.jina_rerank_model

        logger.info("JinaReranker initialized | model=%s", self._model)

    # def rerank(
    #     self,
    #     query: str,
    #     candidates: list[SearchResult],
    #     top_n: int = 5,
    # ) -> list[SearchResult]:
    #     """Sync Jina rerank cũ. Dùng rerank_async()."""

    async def rerank_async(
        self,
        query: str,
        candidates: list[SearchResult],
        top_n: int = 5,
    ) -> list[SearchResult]:
        """Chấm điểm lại candidates bằng Jina Rerank API qua async HTTP."""
        if not candidates:
            return []

        documents = [c.content for c in candidates]
        top_n = min(top_n, len(candidates))

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "query": query,
            "documents": documents,
            "top_n": top_n,
        }
        start = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    _JINA_RERANK_URL,
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            logger.error("Jina async rerank failed | error=%s", exc)
            raise RuntimeError(
                f"Jina Rerank API call failed: {exc}"
            ) from exc

        reranked: list[SearchResult] = []

        for item in data["results"]:
            original = candidates[item["index"]]
            updated = replace(original, score=item["relevance_score"])
            reranked.append(updated)

        logger.debug(
            "Jina async rerank done | candidates=%d | top_n=%d | "
            "top_score=%.4f | latency=%.1fms",
            len(candidates), top_n,
            reranked[0].score if reranked else 0.0,
            (time.perf_counter() - start) * 1000.0,
        )

        return reranked


# ---------------------------------------------------------------------------
# Factory + Singleton — tạo reranker đúng provider, cache instance
# ---------------------------------------------------------------------------

_reranker_instance: BaseReranker | None = None


def get_reranker() -> BaseReranker:
    """Factory function — trả về singleton reranker theo RERANKER_PROVIDER.

    Đọc ``reranker_provider`` từ Settings ("cohere" hoặc "jina"),
    tạo instance lần đầu và cache cho các lần gọi sau.

    Returns:
        Instance của CohereReranker hoặc JinaReranker.

    Raises:
        ValueError: Nếu provider không được hỗ trợ.
    """
    global _reranker_instance  # noqa: PLW0603

    if _reranker_instance is not None:
        return _reranker_instance

    settings = get_settings()
    provider = settings.reranker_provider

    if provider == "cohere":
        _reranker_instance = CohereReranker()
    elif provider == "jina":
        _reranker_instance = JinaReranker()
    else:
        raise ValueError(
            f"Reranker provider '{provider}' không được hỗ trợ. "
            f"Chọn 'cohere' hoặc 'jina'."
        )

    logger.info("Reranker factory | provider=%s", provider)
    return _reranker_instance

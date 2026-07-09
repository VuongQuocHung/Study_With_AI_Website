from __future__ import annotations

import asyncio
import time

from openai import AsyncOpenAI, OpenAI

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger

logger = get_logger(__name__)


class OpenAIEmbedder:
    """Singleton. Gọi OpenAI text-embedding-3 để chuyển text thành vector.

    Cách dùng:
        embedder = OpenAIEmbedder()  # Luôn trả về cùng một instance
        vector = embedder.embed_query("Cây nhị phân là gì?")
    """

    _instance: OpenAIEmbedder | None = None

    def __new__(cls) -> OpenAIEmbedder:
        """Tạo hoặc trả về instance duy nhất (Singleton pattern).

        Returns:
            Instance duy nhất của OpenAIEmbedder.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            cls._instance._client = OpenAI(api_key=settings.openai_api_key)
            cls._instance._openai_api_key = settings.openai_api_key
            cls._instance._async_client = None
            cls._instance._async_loop_id = None
            cls._instance._model = settings.embedding_model
            cls._instance._dimension = settings.embedding_dimension
            cls._instance._batch_size = settings.embedding_batch_size

            logger.info(
                "OpenAIEmbedder initialized | model=%s | dim=%d | batch_size=%d",
                cls._instance._model,
                cls._instance._dimension,
                cls._instance._batch_size,
            )

        return cls._instance

    # ── Internal helper ──────────────────────────────────────────────────

    # def _embed(self, texts: list[str]) -> list[list[float]]:
    #     """Sync embed cũ. Dùng _embed_async()."""

    def _get_async_client(self) -> AsyncOpenAI:
        loop_id = id(asyncio.get_running_loop())
        if self._async_client is None or self._async_loop_id != loop_id:
            self._async_client = AsyncOpenAI(api_key=self._openai_api_key)
            self._async_loop_id = loop_id
        return self._async_client

    async def _embed_async(self, texts: list[str]) -> list[list[float]]:
        """Gọi OpenAI API async để embed một batch text."""
        start = time.perf_counter()
        try:
            response = await self._get_async_client().embeddings.create(
                model=self._model,
                input=texts,
                dimensions=self._dimension,
            )
            embeddings = [item.embedding for item in response.data]
            logger.debug(
                "OpenAI async embed done | texts=%d | latency=%.1fms",
                len(texts), (time.perf_counter() - start) * 1000.0,
            )
            return embeddings

        except Exception as exc:
            logger.error("OpenAI async embed failed | error=%s", exc)
            raise RuntimeError(f"OpenAI embedding API call failed: {exc}") from exc

    # ── Public API ───────────────────────────────────────────────────────

    def embed_document(self, text: str) -> list[float]:
        """Embed một chunk văn bản để lưu vào vector DB.

        Args:
            text: Nội dung chunk cần embed.

        Returns:
            Vector embedding dạng list float, kích thước = embedding_dimension.

        Raises:
            RuntimeError: Nếu API call thất bại.
        """
        return asyncio.run(self._embed_async([text]))[0]

    # def embed_query(self, text: str) -> list[float]:
    #     """Sync query embedding cũ. Dùng embed_query_async()."""

    async def embed_query_async(self, text: str) -> list[float]:
        """Embed câu hỏi của sinh viên bằng OpenAI async client."""
        return (await self._embed_async([text]))[0]

    # def embed_batch(
    #     self, texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT"
    # ) -> list[list[float]]:
    #     """Sync batch embedding cũ. Dùng embed_batch_async()."""

    async def embed_batch_async(
        self, texts: list[str], task_type: str = "RETRIEVAL_DOCUMENT"
    ) -> list[list[float]]:
        """Embed nhiều văn bản bằng OpenAI async client."""
        if not texts:
            return []

        all_embeddings: list[list[float]] = []

        for i in range(0, len(texts), self._batch_size):
            batch = texts[i : i + self._batch_size]
            logger.debug(
                "Async embedding batch %d/%d | size=%d",
                (i // self._batch_size) + 1,
                (len(texts) + self._batch_size - 1) // self._batch_size,
                len(batch),
            )
            batch_embeddings = await self._embed_async(batch)
            all_embeddings.extend(batch_embeddings)

        logger.info("Async batch embedding complete | total=%d", len(all_embeddings))
        return all_embeddings

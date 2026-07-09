"""Qdrant vector database client — Singleton wrapper cho Qdrant Cloud.

Lấy QDRANT_URL, QDRANT_API_KEY, QDRANT_COLLECTION_NAME từ Settings.
Tự động tạo collection (cosine similarity) nếu chưa tồn tại.
"""

from __future__ import annotations

import asyncio
import time

from qdrant_client import AsyncQdrantClient, QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PayloadSchemaType,
    PointStruct,
    VectorParams,
)

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import Chunk, SearchResult
from src.modules.content.vectordb.base import AbstractVectorDB

logger = get_logger(__name__)

# Batch size khi upsert vào Qdrant (tránh request quá lớn)
_UPSERT_BATCH_SIZE = 100

# Các payload field dùng để filter (RetrievalPipeline._build_filters()) —
# Qdrant Cloud yêu cầu phải tạo index trước khi filter trên field đó,
# nếu không sẽ lỗi 400 "Index required but not found".
_INDEXED_PAYLOAD_FIELDS: dict[str, PayloadSchemaType] = {
    "difficulty_level": PayloadSchemaType.KEYWORD,
}


class QdrantDB(AbstractVectorDB):
    """Singleton. Kết nối đến Qdrant Cloud.

    Lấy QDRANT_URL và QDRANT_API_KEY từ Settings.
    Tự động tạo collection nếu chưa tồn tại khi khởi tạo lần đầu.

    Cách dùng:
        db = QdrantDB()  # Luôn trả về cùng một instance
        db.upsert(chunks, embeddings)
        results = db.query(query_vector, top_k=5)
    """

    _instance: QdrantDB | None = None

    def __new__(cls) -> QdrantDB:
        """Tạo hoặc trả về instance duy nhất (Singleton pattern).

        Lần đầu khởi tạo sẽ tạo Qdrant client và kiểm tra/tạo collection.

        Returns:
            Instance duy nhất của QdrantDB.
        """
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            settings = get_settings()

            # Khởi tạo Qdrant client
            cls._instance._client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key,
                timeout=60.0,
            )
            cls._instance._qdrant_url = settings.qdrant_url
            cls._instance._qdrant_api_key = settings.qdrant_api_key
            cls._instance._async_client = None
            cls._instance._async_loop_id = None
            cls._instance._collection_name = settings.qdrant_collection_name
            cls._instance._dimension = settings.embedding_dimension

            # Tự động tạo collection nếu chưa tồn tại
            cls._instance._ensure_collection()

            logger.info(
                "QdrantDB initialized | url=%s | collection=%s | dim=%d",
                settings.qdrant_url,
                settings.qdrant_collection_name,
                settings.embedding_dimension,
            )

        return cls._instance

    def _ensure_collection(self) -> None:
        """Kiểm tra và tạo collection nếu chưa tồn tại.

        Collection sử dụng Cosine distance (phù hợp với OpenAI embeddings).
        Sau đó đảm bảo các payload field cần filter đã có index — Qdrant
        Cloud không cho filter trên field chưa có index (lỗi 400 "Index
        required but not found"), nên bước này cần chạy cả khi collection
        đã tồn tại từ trước (tạo lúc chưa có index).
        """
        collections = self._client.get_collections().collections
        exists = any(c.name == self._collection_name for c in collections)

        if not exists:
            self._client.create_collection(
                collection_name=self._collection_name,
                vectors_config=VectorParams(
                    size=self._dimension,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(
                "Collection created | name=%s | dim=%d | distance=cosine",
                self._collection_name, self._dimension,
            )
        else:
            logger.debug("Collection already exists | name=%s", self._collection_name)

        self._ensure_payload_indexes()

    def _ensure_payload_indexes(self) -> None:
        """Tạo payload index cho các field dùng để filter (nếu chưa có).

        Idempotent — gọi lại nhiều lần không gây lỗi, nên có thể chạy mỗi
        lần khởi tạo QdrantDB mà không cần kiểm tra trước field nào đã
        có index.
        """
        for field_name, field_schema in _INDEXED_PAYLOAD_FIELDS.items():
            self._client.create_payload_index(
                collection_name=self._collection_name,
                field_name=field_name,
                field_schema=field_schema,
            )
            logger.debug(
                "Payload index ensured | collection=%s | field=%s | schema=%s",
                self._collection_name, field_name, field_schema,
            )

    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        """Chèn hoặc cập nhật chunks và vector tương ứng vào Qdrant.

        Mỗi chunk được lưu dưới dạng một point trong Qdrant với:
            - id: chunk.id (UUID string)
            - vector: embedding tương ứng
            - payload: content, section_title, doc_id, parent_id, metadata

        Tự động chia thành batch để tránh request quá lớn.

        Args:
            chunks: Danh sách chunk cần lưu.
            embeddings: Danh sách vector embedding tương ứng.

        Raises:
            ValueError: Nếu số lượng chunks và embeddings không khớp nhau.
            ConnectionError: Nếu không kết nối được đến Qdrant.
        """
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"Số lượng chunks ({len(chunks)}) và embeddings "
                f"({len(embeddings)}) không khớp nhau."
            )

        if not chunks:
            logger.warning("Upsert called with empty chunks list, skipping.")
            return

        # Tạo PointStruct cho mỗi chunk
        points = [
            PointStruct(
                id=chunk.id,
                vector=embedding,
                payload={
                    "content": chunk.content,
                    "section_title": chunk.section_title,
                    "doc_id": chunk.doc_id,
                    "parent_id": chunk.parent_id,
                    **chunk.metadata,
                },
            )
            for chunk, embedding in zip(chunks, embeddings)
        ]

        # Upsert theo batch
        for i in range(0, len(points), _UPSERT_BATCH_SIZE):
            batch = points[i : i + _UPSERT_BATCH_SIZE]
            self._client.upsert(
                collection_name=self._collection_name,
                points=batch,
            )
            logger.debug(
                "Upsert batch %d/%d | size=%d",
                (i // _UPSERT_BATCH_SIZE) + 1,
                (len(points) + _UPSERT_BATCH_SIZE - 1) // _UPSERT_BATCH_SIZE,
                len(batch),
            )

        logger.info(
            "Upsert complete | collection=%s | total_points=%d",
            self._collection_name, len(points),
        )

    # def query(
    #     self,
    #     query_vector: list[float],
    #     top_k: int,
    #     filters: dict | None = None,
    # ) -> list[SearchResult]:
    #     """Sync Qdrant query cũ. Dùng query_async()."""

    def _get_async_client(self) -> AsyncQdrantClient:
        loop_id = id(asyncio.get_running_loop())
        if self._async_client is None or self._async_loop_id != loop_id:
            self._async_client = AsyncQdrantClient(
                url=self._qdrant_url,
                api_key=self._qdrant_api_key,
                timeout=60.0,
            )
            self._async_loop_id = loop_id
        return self._async_client

    async def query_async(
        self,
        query_vector: list[float],
        top_k: int,
        filters: dict | None = None,
    ) -> list[SearchResult]:
        """Tìm top_k chunk gần nhất bằng Qdrant async client."""
        start = time.perf_counter()
        qdrant_filter = self._build_filter(filters) if filters else None

        results = await self._get_async_client().query_points(
            collection_name=self._collection_name,
            query=query_vector,
            limit=top_k,
            query_filter=qdrant_filter,
            with_payload=True,
        )

        search_results: list[SearchResult] = []
        for point in results.points:
            payload = point.payload or {}
            metadata = {
                k: v for k, v in payload.items()
                if k not in ("content", "section_title", "doc_id", "parent_id")
            }

            search_results.append(
                SearchResult(
                    id=str(point.id),
                    content=payload.get("content", ""),
                    section_title=payload.get("section_title", ""),
                    source=payload.get("doc_id", ""),
                    score=point.score,
                    metadata=metadata,
                )
            )

        logger.debug(
            "Async query complete | top_k=%d | results=%d | top_score=%.4f "
            "| latency=%.1fms",
            top_k, len(search_results),
            search_results[0].score if search_results else 0.0,
            (time.perf_counter() - start) * 1000.0,
        )

        return search_results

    def delete(self, chunk_ids: list[str]) -> None:
        """Xoá các chunks theo danh sách ID.

        Args:
            chunk_ids: Danh sách ID (UUID string) của chunks cần xoá.

        Raises:
            ConnectionError: Nếu không kết nối được đến Qdrant.
        """
        if not chunk_ids:
            return

        self._client.delete(
            collection_name=self._collection_name,
            points_selector=chunk_ids,
        )

        logger.info(
            "Deleted %d points | collection=%s",
            len(chunk_ids), self._collection_name,
        )

    def count(self) -> int:
        """Đếm tổng số vector (point) trong collection.

        Returns:
            Số lượng vector hiện có trong collection.

        Raises:
            ConnectionError: Nếu không kết nối được đến Qdrant.
        """
        info = self._client.get_collection(self._collection_name)
        return info.points_count

    def health_check(self) -> bool:
        """Kiểm tra kết nối đến Qdrant còn hoạt động không.

        Returns:
            True nếu kết nối bình thường, False nếu có lỗi.
        """
        try:
            self._client.get_collections()
            return True
        except Exception as exc:
            logger.error("Qdrant health check failed | error=%s", exc)
            return False

    @staticmethod
    def _build_filter(filters: dict) -> Filter:
        """Chuyển dict filters thành Qdrant Filter object.

        Mỗi key-value trong dict trở thành một FieldCondition với MatchValue.
        Tất cả conditions kết hợp bằng "must" (AND logic).

        Args:
            filters: Dict lọc theo metadata.
                VD: {"subject": "Cấu trúc dữ liệu và giải thuật",
                     "difficulty_level": "medium"}

        Returns:
            Qdrant Filter object.
        """
        conditions = [
            FieldCondition(
                key=key,
                match=MatchValue(value=value),
            )
            for key, value in filters.items()
        ]

        return Filter(must=conditions)

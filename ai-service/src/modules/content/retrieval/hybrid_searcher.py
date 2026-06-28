"""Hybrid Searcher — kết hợp semantic search (Qdrant) và keyword search (BM25).

Luồng xử lý:
    1. Embed query bằng OpenAIEmbedder  → vector
    2. Semantic search trên Qdrant       → semantic_results
    3. BM25 keyword search               → bm25_results
    4. RRF fusion gộp hai danh sách      → merged_results
    5. Áp dụng metadata filter (nếu có)  → filtered_results
"""

from __future__ import annotations

import logging
from pathlib import Path

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.embedding.openai_embedder import OpenAIEmbedder
from src.modules.content.indexing.bm25_index import BM25Index
from src.modules.content.models.schemas import SearchResult
from src.modules.content.retrieval.rrf_fusion import rrf_fusion
from src.modules.content.vectordb.qdrant_client import QdrantDB

logger = get_logger(__name__)


class HybridSearcher:
    """Chạy semantic search và BM25 search song song, sau đó gộp kết quả.

    Luồng xử lý:
        1. Embed query bằng OpenAIEmbedder
        2. Chạy semantic search trên Qdrant
        3. Chạy BM25 search
        4. Gộp kết quả bằng rrf_fusion()
        5. Áp dụng metadata filter nếu có

    Class này giữ reference đến OpenAIEmbedder, QdrantDB, và BM25Index.
    """

    def __init__(self) -> None:
        """Khởi tạo HybridSearcher.

        Lấy các singleton instance: OpenAIEmbedder, QdrantDB.
        Tạo BM25Index và thử load từ đĩa nếu có file index sẵn.
        """
        settings = get_settings()

        # Singleton instances
        self._embedder = OpenAIEmbedder()
        self._qdrant = QdrantDB()

        # BM25 — thử load từ đĩa, nếu không có thì giữ trạng thái chưa build
        self._bm25 = BM25Index()
        bm25_path = settings.bm25_store_path

        if Path(bm25_path).is_file():
            try:
                self._bm25.load(bm25_path)
                logger.info(
                    "BM25 index loaded from disk | path=%s | size=%d",
                    bm25_path, self._bm25.size,
                )
            except (FileNotFoundError, ValueError) as exc:
                logger.warning(
                    "BM25 index load failed, will run semantic-only | error=%s",
                    exc,
                )
        else:
            logger.info(
                "BM25 index file not found, will run semantic-only "
                "until build() is called | path=%s",
                bm25_path,
            )

        logger.info("HybridSearcher initialized")

    def search(
        self,
        query: str,
        top_k: int = 10,
        filters: dict | None = None,
    ) -> list[SearchResult]:
        """Chạy hybrid search và trả về kết quả đã được gộp và xếp hạng.

        Kết hợp kết quả từ semantic search (Qdrant) và keyword search (BM25),
        sau đó dùng RRF fusion để gộp thành một danh sách duy nhất.

        Nếu BM25 index chưa được build, chỉ chạy semantic search.

        Args:
            query: Câu hỏi hoặc truy vấn của sinh viên.
            top_k: Số lượng kết quả tối đa cần trả về sau khi fusion.
            filters: Dict lọc theo metadata,
                     VD: {"skill": "binary tree", "difficulty_level": "beginner"}.
                     None nếu không cần lọc.

        Returns:
            Danh sách SearchResult đã sắp xếp theo RRF score giảm dần.
        """
        # ── 1. Embed query ────────────────────────────────────────────────
        query_vector = self._embedder.embed_query(query)

        # ── 2. Semantic search trên Qdrant ────────────────────────────────
        # Lấy gấp đôi top_k để RRF có nhiều ứng viên hơn
        semantic_top_k = top_k * 2
        semantic_results = self._qdrant.query(
            query_vector=query_vector,
            top_k=semantic_top_k,
            filters=filters,
        )

        logger.debug(
            "Semantic search done | results=%d | top_score=%.4f",
            len(semantic_results),
            semantic_results[0].score if semantic_results else 0.0,
        )

        # ── 3. BM25 keyword search ───────────────────────────────────────
        bm25_results: list[SearchResult] = []

        if self._bm25.is_built:
            bm25_results = self._bm25.query(
                query_text=query,
                top_k=semantic_top_k,
            )

            # Áp dụng metadata filter cho BM25 (BM25Index không hỗ trợ filter native)
            if filters and bm25_results:
                bm25_results = self._apply_metadata_filter(
                    bm25_results, filters
                )

            logger.debug(
                "BM25 search done | results=%d | top_score=%.3f",
                len(bm25_results),
                bm25_results[0].score if bm25_results else 0.0,
            )
        else:
            logger.debug(
                "BM25 index not built, running semantic-only search"
            )

        # ── 4. RRF Fusion ────────────────────────────────────────────────
        if bm25_results:
            # Gộp hai ranked lists bằng RRF
            ranked_lists = [semantic_results, bm25_results]
            merged_results = rrf_fusion(ranked_lists)
        else:
            # Chỉ có semantic results → dùng trực tiếp
            merged_results = semantic_results

        # ── 5. Cắt về top_k ──────────────────────────────────────────────
        final_results = merged_results[:top_k]

        logger.info(
            "HybridSearch complete | query='%s' | semantic=%d | bm25=%d "
            "| merged=%d | final=%d",
            query[:60],
            len(semantic_results),
            len(bm25_results),
            len(merged_results),
            len(final_results),
        )

        return final_results

    @staticmethod
    def _apply_metadata_filter(
        results: list[SearchResult],
        filters: dict,
    ) -> list[SearchResult]:
        """Lọc kết quả BM25 theo metadata filter.

        BM25Index không hỗ trợ filter native → phải lọc thủ công
        sau khi query. Mỗi key-value trong filters phải match
        giá trị tương ứng trong chunk metadata (AND logic).

        Args:
            results: Kết quả BM25 chưa lọc.
            filters: Dict lọc theo metadata.

        Returns:
            Danh sách SearchResult đã lọc.
        """
        filtered: list[SearchResult] = []

        for result in results:
            match = all(
                result.metadata.get(key) == value
                for key, value in filters.items()
            )
            if match:
                filtered.append(result)

        return filtered

if __name__ == "__main__":
    import pprint
    searcher = HybridSearcher()
    pprint.pprint(searcher.search(query = "thuật toán Dijkstra"))
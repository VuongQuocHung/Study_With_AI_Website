"""Retrieval Pipeline — điều phối toàn bộ luồng retrieval cho một câu hỏi.

Luồng xử lý (đã bỏ compressor):
    câu hỏi thô
    → transform_query()  (tách thành sub-queries)
    → HybridSearcher     (semantic + BM25 cho từng sub-query)
    → rrf_fusion()       (gộp kết quả từ tất cả sub-queries)
    → Reranker           (chấm điểm lại bằng Cohere/Jina)
    → trả về chunks cuối cùng
"""

from __future__ import annotations

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import SearchResult
from src.modules.content.retrieval.hybrid_searcher import HybridSearcher
from src.modules.content.retrieval.query_transformer import transform_query
from src.modules.content.retrieval.reranker import get_reranker
from src.modules.content.retrieval.rrf_fusion import rrf_fusion
from src.modules.content.student.profile import StudentProfile

logger = get_logger(__name__)


class RetrievalPipeline:
    """Điều phối toàn bộ luồng retrieval cho một câu hỏi.

    Luồng xử lý:
        câu hỏi thô
        → transform_query() (tách thành sub-queries)
        → HybridSearcher (semantic + BM25 cho từng sub-query)
        → rrf_fusion() (gộp tất cả kết quả)
        → Reranker (chấm điểm lại bằng Cohere/Jina)
        → trả về chunks cuối cùng
    """

    def __init__(self) -> None:
        """Khởi tạo RetrievalPipeline.

        Tạo các component cần thiết: HybridSearcher, Reranker.
        """
        settings = get_settings()

        self._searcher = HybridSearcher()
        self._reranker = get_reranker()
        self._rerank_top_n = settings.rerank_top_n

        logger.info("RetrievalPipeline initialized")

    def retrieve(
        self,
        query: str,
        student_profile: StudentProfile,
        top_k: int = 10,
        strategy: str = "decompose",
    ) -> list[SearchResult]:
        """Chạy toàn bộ pipeline retrieval.

        Sử dụng student_profile để:
        - Inject metadata filter phù hợp với topic và level hiện tại.
        - VD: sinh viên level "beginner" → ưu tiên chunk difficulty_level "beginner".

        Args:
            query: Câu hỏi gốc của sinh viên.
            student_profile: Profile sinh viên, dùng để cá nhân hóa retrieval.
            top_k: Số lượng chunk cuối cùng cần trả về.
            strategy: Chiến lược transform query ("decompose", "hyde", "step_back").

        Returns:
            Danh sách SearchResult đã qua đầy đủ pipeline xử lý.
        """
        logger.info(
            "Retrieval started | query='%s' | strategy=%s | "
            "student=%s | top_k=%d",
            query[:80], strategy,
            student_profile.student_id if hasattr(student_profile, 'student_id') else "unknown",
            top_k,
        )

        # ── 1. Build metadata filters từ student profile ─────────────
        filters = self._build_filters(student_profile)

        # ── 2. Transform query → sub-queries ─────────────────────────
        sub_queries = transform_query(query, strategy=strategy)

        logger.debug(
            "Query transformed | strategy=%s | sub_queries=%d | queries=%s",
            strategy, len(sub_queries), sub_queries,
        )

        # ── 3. Hybrid search cho từng sub-query ──────────────────────
        # Lấy nhiều hơn top_k để reranker có đủ ứng viên
        search_top_k = max(top_k * 3, self._rerank_top_n * 2)

        all_search_results: list[list[SearchResult]] = []

        for i, sub_query in enumerate(sub_queries):
            results = self._searcher.search(
                query=sub_query,
                top_k=search_top_k,
                # filters=filters,
            )
            all_search_results.append(results)

            logger.debug(
                "Sub-query %d/%d searched | query='%s' | results=%d",
                i + 1, len(sub_queries), sub_query[:60], len(results),
            )

        # ── 4. Gộp kết quả từ tất cả sub-queries bằng RRF ──────────
        if len(all_search_results) > 1:
            merged_results = rrf_fusion(all_search_results)
        elif all_search_results:
            merged_results = all_search_results[0]
        else:
            logger.warning("No search results found for any sub-query")
            return []

        logger.debug(
            "Results merged | unique_chunks=%d", len(merged_results),
        )

        # ── 5. Rerank — chấm điểm lại bằng Cohere/Jina ─────────────
        # Cắt xuống trước khi gửi reranker (tiết kiệm API cost)
        candidates_for_rerank = merged_results[: self._rerank_top_n * 2]

        if candidates_for_rerank:
            reranked_results = self._reranker.rerank(
                query=query,  # Dùng query GỐC, không dùng sub-query
                candidates=candidates_for_rerank,
                top_n=top_k,
            )
        else:
            reranked_results = []

        logger.info(
            "Retrieval complete | query='%s' | final_results=%d | "
            "top_score=%.8f",
            query[:60],
            len(reranked_results),
            reranked_results[0].score if reranked_results else 0.0,
        )

        return reranked_results

    @staticmethod
    def _build_filters(student_profile: StudentProfile) -> dict | None:
        """Xây dựng metadata filter từ student profile.

        Ánh xạ ability_level của sinh viên sang difficulty_level phù hợp:
            - beginner     → ưu tiên chunk "easy"
            - intermediate → ưu tiên chunk "medium"
            - advanced     → không filter (xem tất cả)

        Args:
            student_profile: Profile sinh viên.

        Returns:
            Dict filter cho metadata, hoặc None nếu không cần filter.
        """
        ability = student_profile.get_ability_level()

        if ability is None:
            return None

        # Mapping ability → difficulty filter
        ability_to_difficulty = {
            "beginner": "easy",
            "intermediate": "medium",
        }

        difficulty = ability_to_difficulty.get(ability)

        if difficulty is None:
            # advanced hoặc unknown → không filter, xem tất cả
            return None

        filters = {"difficulty_level": difficulty}

        logger.debug(
            "Filters built from profile | ability=%s | filters=%s",
            ability, filters,
        )

        return filters
    
if __name__ == "__main__":
    stupro = StudentProfile(student_id="123")
    retriever = RetrievalPipeline()
    import pprint
    pprint.pprint(retriever.retrieve(query="thuật toán Dijkstra", student_profile=stupro))

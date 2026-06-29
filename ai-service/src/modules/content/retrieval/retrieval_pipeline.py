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

import asyncio

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import SearchResult
from src.modules.content.retrieval.hybrid_searcher import HybridSearcher
from src.modules.content.retrieval.query_transformer import transform_query_async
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

    # def retrieve(
    #     self,
    #     query: str,
    #     student_profile: StudentProfile,
    #     top_k: int = 10,
    #     strategy: str = "decompose",
    # ) -> list[SearchResult]:
    #     """Sync retrieval cũ. Dùng retrieve_async()."""

    async def retrieve_async(
        self,
        query: str,
        student_profile: StudentProfile,
        top_k: int = 10,
        strategy: str = "decompose",
    ) -> list[SearchResult]:
        """Chạy toàn bộ pipeline retrieval bằng async I/O cho chatbot path."""
        logger.info(
            "Async retrieval started | query='%s' | strategy=%s | "
            "student=%s | top_k=%d",
            query[:80], strategy,
            student_profile.student_id if hasattr(student_profile, 'student_id') else "unknown",
            top_k,
        )

        filters = self._build_filters(student_profile)
        sub_queries = await transform_query_async(query, strategy=strategy)

        logger.debug(
            "Async query transformed | strategy=%s | sub_queries=%d | queries=%s",
            strategy, len(sub_queries), sub_queries,
        )

        search_top_k = max(top_k * 3, self._rerank_top_n * 2)

        all_search_results = await asyncio.gather(
            *[
                self._searcher.search_async(
                    query=sub_query,
                    top_k=search_top_k,
                    # filters=filters,
                )
                for sub_query in sub_queries
            ]
        )

        if len(all_search_results) > 1:
            merged_results = rrf_fusion(all_search_results)
        elif all_search_results:
            merged_results = all_search_results[0]
        else:
            logger.warning("No async search results found for any sub-query")
            return []

        candidates_for_rerank = merged_results[: self._rerank_top_n * 2]

        if candidates_for_rerank:
            reranked_results = await self._reranker.rerank_async(
                query=query,
                candidates=candidates_for_rerank,
                top_n=top_k,
            )
        else:
            reranked_results = []

        logger.info(
            "Async retrieval complete | query='%s' | final_results=%d | "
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
    pprint.pprint(asyncio.run(retriever.retrieve_async(query="thuật toán Dijkstra", student_profile=stupro)))

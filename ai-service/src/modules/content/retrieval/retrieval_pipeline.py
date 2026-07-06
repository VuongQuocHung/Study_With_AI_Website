"""Retrieval Pipeline — điều phối toàn bộ luồng retrieval cho một câu hỏi.

Luồng xử lý (đã bỏ compressor):
    câu hỏi thô
    → transform_query()  (tách thành sub-queries)
    → HybridSearcher + WebSearcher (chạy song song)
    → rrf_fusion()       (gộp kết quả hybrid và web)
    → Reranker           (chấm điểm lại bằng Cohere/Jina)
    → trả về chunks cuối cùng
"""

from __future__ import annotations

import asyncio
import time

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.core.timing import log_latency
from src.modules.content.models.schemas import SearchResult
from src.modules.content.retrieval.hybrid_searcher import HybridSearcher
from src.modules.content.retrieval.query_transformer import transform_query_async
from src.modules.content.retrieval.reranker import get_reranker
from src.modules.content.retrieval.rrf_fusion import rrf_fusion
from src.modules.content.retrieval.web_search import get_web_searcher
from src.modules.content.student.profile import StudentProfile

logger = get_logger(__name__)


class RetrievalPipeline:
    """Điều phối toàn bộ luồng retrieval cho một câu hỏi.

    Luồng xử lý:
        câu hỏi thô
        → transform_query() (tách thành sub-queries)
        → HybridSearcher + WebSearcher (chạy song song)
        → rrf_fusion() (gộp kết quả hybrid và web)
        → Reranker (chấm điểm lại bằng Cohere/Jina)
        → trả về chunks cuối cùng
    """

    def __init__(self) -> None:
        """Khởi tạo RetrievalPipeline.

        Tạo các component cần thiết: HybridSearcher, WebSearcher, Reranker.
        """
        settings = get_settings()

        self._searcher = HybridSearcher()
        self._web_searcher = (
            get_web_searcher() if settings.tavily_api_key.strip() else None
        )
        self._reranker = get_reranker()
        self._default_top_k = settings.retrieval_top_k
        self._rerank_top_n = settings.rerank_top_n
        self._rerank_score_threshold = settings.rerank_score_threshold
        self._search_multiplier = settings.retrieval_search_multiplier
        self._rerank_candidate_multiplier = settings.rerank_candidate_multiplier

        if self._web_searcher is None:
            logger.warning(
                "Web search disabled because TAVILY_API_KEY is not configured"
            )

        logger.info(
            "RetrievalPipeline initialized | web_search_enabled=%s",
            self._web_searcher is not None,
        )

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
        top_k: int | None = None,
        strategy: str = "decompose",
    ) -> list[SearchResult]:
        """Chạy toàn bộ pipeline retrieval bằng async I/O cho chatbot path.

        top_k=None → dùng RETRIEVAL_TOP_K trong .env.
        """
        if top_k is None:
            top_k = self._default_top_k

        logger.info(
            "Async retrieval started | query='%s' | strategy=%s | "
            "student=%s | top_k=%d",
            query[:80], strategy,
            student_profile.student_id if hasattr(student_profile, 'student_id') else "unknown",
            top_k,
        )

        pipeline_start = time.perf_counter()

        filters = self._build_filters(student_profile)

        with log_latency(logger, "retrieval.transform_query", strategy=strategy):
            sub_queries = await transform_query_async(query, strategy=strategy)

        logger.debug(
            "Async query transformed | strategy=%s | sub_queries=%d | queries=%s",
            strategy, len(sub_queries), sub_queries,
        )

        search_top_k = max(
            top_k * self._search_multiplier,
            self._rerank_top_n * self._rerank_candidate_multiplier,
        )

        # Hybrid search chạy cho từng sub-query, còn web search dùng câu hỏi gốc
        # để chỉ tốn một Tavily request. Tất cả awaitable được đưa vào cùng một
        # gather nên hai nhánh thực thi đồng thời.
        with log_latency(
            logger,
            "retrieval.parallel_search",
            sub_queries=len(sub_queries),
            web_search_enabled=self._web_searcher is not None,
        ):
            parallel_results = await asyncio.gather(
                *(
                    self._searcher.search_async(
                        query=sub_query,
                        top_k=search_top_k,
                        # filters=filters,
                    )
                    for sub_query in sub_queries
                ),
                self._search_web_safely(query),
            )

        all_hybrid_results = parallel_results[:-1]
        web_results = parallel_results[-1]

        # Gộp các sub-query hybrid trước, sau đó mới gộp hai nguồn hybrid/web.
        # Cách này tránh việc nhiều sub-query làm hybrid có nhiều "phiếu" RRF
        # hơn web search.
        if len(all_hybrid_results) > 1:
            with log_latency(logger, "retrieval.hybrid_query_fusion"):
                hybrid_results = rrf_fusion(all_hybrid_results)
        elif all_hybrid_results:
            hybrid_results = all_hybrid_results[0]
        else:
            hybrid_results = []

        retrieval_sources = [
            results for results in (hybrid_results, web_results) if results
        ]

        if len(retrieval_sources) > 1:
            with log_latency(logger, "retrieval.source_fusion"):
                merged_results = rrf_fusion(retrieval_sources)
        elif retrieval_sources:
            merged_results = retrieval_sources[0]
        else:
            logger.warning("No hybrid or web search results found")
            return []

        logger.debug(
            "Parallel search complete | hybrid_results=%d | web_results=%d",
            len(hybrid_results),
            len(web_results),
        )

        candidates_for_rerank = merged_results[
            : self._rerank_top_n * self._rerank_candidate_multiplier
        ]

        if candidates_for_rerank:
            with log_latency(
                logger, "retrieval.rerank", candidates=len(candidates_for_rerank)
            ):
                reranked_results = await self._reranker.rerank_async(
                    query=query,
                    candidates=candidates_for_rerank,
                    top_n=top_k,
                )
        else:
            reranked_results = []

        # Lọc bỏ những chunk có điểm relevance quá thấp — chỉ giữ lại
        # kết quả thật sự liên quan tới câu hỏi. Ngưỡng lấy từ .env
        # (rerank_score_threshold); đặt 0.0 để tắt lọc.
        if self._rerank_score_threshold > 0.0:
            kept = [
                r for r in reranked_results
                if r.score >= self._rerank_score_threshold
            ]
            logger.debug(
                "Threshold filter applied | threshold=%.4f | "
                "before=%d | after=%d",
                self._rerank_score_threshold,
                len(reranked_results), len(kept),
            )
            reranked_results = kept

        total_latency_ms = (time.perf_counter() - pipeline_start) * 1000.0

        logger.info(
            "Async retrieval complete | query='%s' | final_results=%d | "
            "top_score=%.8f | latency=%.1fms",
            query[:60],
            len(reranked_results),
            reranked_results[0].score if reranked_results else 0.0,
            total_latency_ms,
        )

        return reranked_results

    async def _search_web_safely(self, query: str) -> list[SearchResult]:
        """Chạy web search nhưng không để lỗi Tavily làm hỏng hybrid retrieval."""
        if self._web_searcher is None:
            return []

        try:
            return await self._web_searcher.search_async(query=query)
        except Exception as exc:
            logger.warning(
                "Web search failed, continuing with hybrid results | error=%s",
                exc,
            )
            return []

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
    query = input("Hãy nhập query: ")
    pprint.pprint(asyncio.run(retriever.retrieve_async(query=query, student_profile=stupro)))

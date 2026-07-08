"""Web Search — tìm kiếm kiến thức trên internet bằng Tavily Search API.

Tại sao cần web search:
    RAG chỉ trả lời được trong phạm vi tài liệu đã index (Qdrant + BM25).
    Khi câu hỏi vượt ngoài corpus (kiến thức mới, sự kiện cập nhật, chủ đề
    chưa có trong giáo trình), web search bổ sung ngữ cảnh từ internet để
    LLM không phải "bịa". Kết quả được chuẩn hoá về ``SearchResult`` để dùng
    chung pipeline với semantic/BM25/rerank.

Provider:
    - Tavily: search engine tối ưu cho LLM/RAG, trả về nội dung đã trích xuất
      sẵn (không cần tự crawl HTML). Free tier 1000 credits/tháng.
      Docs: https://docs.tavily.com/

Cấu hình qua .env:
    TAVILY_API_KEY, TAVILY_SEARCH_DEPTH ("basic"|"advanced"), TAVILY_MAX_RESULTS.
"""

from __future__ import annotations

import time
from abc import ABC

import httpx

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import SearchResult

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Abstract base — interface chung cho mọi web searcher
# ---------------------------------------------------------------------------


class BaseWebSearcher(ABC):
    """Interface chung cho web searcher, bất kể provider nào."""

    async def search_async(
        self,
        query: str,
        max_results: int = 5,
    ) -> list[SearchResult]:
        """Tìm kiếm trên web và trả về danh sách SearchResult."""
        raise NotImplementedError


# ---------------------------------------------------------------------------
# Tavily Web Searcher
# ---------------------------------------------------------------------------

_TAVILY_SEARCH_URL = "https://api.tavily.com/search"


class TavilyWebSearcher(BaseWebSearcher):
    """Tìm kiếm web bằng Tavily Search API.

    Tavily trả về các đoạn nội dung đã trích xuất sẵn cho từng URL cùng điểm
    relevance ([0, 1]), rất phù hợp để nhét thẳng vào ngữ cảnh của LLM.

    Attributes:
        _api_key: Tavily API key (dạng "tvly-...").
        _search_depth: "basic" (nhanh, rẻ) hoặc "advanced" (sâu, chính xác hơn).
        _default_max_results: Số kết quả mặc định khi caller không truyền.
    """

    def __init__(self) -> None:
        """Khởi tạo Tavily searcher từ cấu hình trong Settings."""
        settings = get_settings()
        self._api_key = settings.tavily_api_key
        self._search_depth = settings.tavily_search_depth
        self._default_max_results = settings.tavily_max_results

        logger.info(
            "TavilyWebSearcher initialized | search_depth=%s | max_results=%d",
            self._search_depth, self._default_max_results,
        )

    async def search_async(
        self,
        query: str,
        max_results: int | None = None,
    ) -> list[SearchResult]:
        """Tìm kiếm trên web qua Tavily API (async HTTP, không block event loop).

        Args:
            query: Câu truy vấn cần tìm.
            max_results: Số kết quả tối đa. None → dùng TAVILY_MAX_RESULTS.

        Returns:
            Danh sách SearchResult đã sắp theo relevance giảm dần. List rỗng
            nếu query rỗng.

        Raises:
            RuntimeError: Khi gọi Tavily API thất bại.
        """
        if not query.strip():
            return []

        top_n = max_results if max_results is not None else self._default_max_results

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "query": query,
            "search_depth": self._search_depth,
            "max_results": top_n,
            "include_answer": False,
            "include_raw_content": False,
        }
        start = time.perf_counter()

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    _TAVILY_SEARCH_URL,
                    headers=headers,
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            logger.error("Tavily async search failed | error=%s", exc)
            raise RuntimeError(f"Tavily Search API call failed: {exc}") from exc

        results = self._parse_results(data.get("results", []))

        logger.info(
            "Async web search complete | query='%s' | results=%d | "
            "top_score=%.4f | latency=%.1fms",
            query,
            len(results),
            results[0].score if results else 0.0,
            (time.perf_counter() - start) * 1000.0,
        )

        return results

    @staticmethod
    def _parse_results(raw_results: list[dict]) -> list[SearchResult]:
        """Chuẩn hoá kết quả thô của Tavily về danh sách SearchResult."""
        parsed: list[SearchResult] = []

        for item in raw_results:
            url = item.get("url", "")
            title = item.get("title", "")
            parsed.append(
                SearchResult(
                    id=url,
                    content=item.get("content", ""),
                    section_title=title,
                    source=url,
                    score=float(item.get("score", 0.0)),
                    metadata={
                        "url": url,
                        "title": title,
                        "published_date": item.get("published_date"),
                        "origin": "web",
                    },
                )
            )

        return parsed


# ---------------------------------------------------------------------------
# Factory + Singleton — tạo web searcher, cache instance
# ---------------------------------------------------------------------------

_web_searcher_instance: BaseWebSearcher | None = None


def get_web_searcher() -> BaseWebSearcher:
    """Factory function — trả về singleton web searcher (Tavily).

    Tạo instance lần đầu và cache lại cho các lần gọi sau.

    Returns:
        Instance của TavilyWebSearcher.

    Raises:
        ValueError: Nếu thiếu TAVILY_API_KEY trong cấu hình.
    """
    global _web_searcher_instance  # noqa: PLW0603

    if _web_searcher_instance is not None:
        return _web_searcher_instance

    settings = get_settings()
    if not settings.tavily_api_key:
        raise ValueError(
            "Thiếu TAVILY_API_KEY. Thêm khoá vào .env để dùng web search."
        )

    _web_searcher_instance = TavilyWebSearcher()
    logger.info("Web searcher factory | provider=tavily")
    return _web_searcher_instance


if __name__ == "__main__":
    import asyncio
    import pprint
    async def main(query: str):
        web_searcher = get_web_searcher()
        result = await web_searcher.search_async(query=query)
        pprint.pprint(result)
    
    query = input("Nhập truy vấn: ")   
    asyncio.run(main(query))
from __future__ import annotations

import asyncio
import importlib.util
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from src.modules.content.models.schemas import SearchResult


def _component_stub(module_name: str, **attributes: object) -> ModuleType:
    module = ModuleType(module_name)
    for name, value in attributes.items():
        setattr(module, name, value)
    return module


async def _unused_transform(query: str, strategy: str) -> list[str]:
    del strategy
    return [query]


def _load_pipeline_module() -> ModuleType:
    """Load riêng orchestration module, không cần client dịch vụ bên ngoài."""
    stubs = {
        "src.modules.content.retrieval.hybrid_searcher": _component_stub(
            "src.modules.content.retrieval.hybrid_searcher",
            HybridSearcher=object,
        ),
        "src.modules.content.retrieval.query_transformer": _component_stub(
            "src.modules.content.retrieval.query_transformer",
            transform_query_async=_unused_transform,
        ),
        "src.modules.content.retrieval.reranker": _component_stub(
            "src.modules.content.retrieval.reranker",
            get_reranker=lambda: None,
        ),
        "src.modules.content.retrieval.web_search": _component_stub(
            "src.modules.content.retrieval.web_search",
            get_web_searcher=lambda: None,
        ),
    }
    module_path = (
        Path(__file__).parents[1]
        / "src/modules/content/retrieval/retrieval_pipeline.py"
    )
    spec = importlib.util.spec_from_file_location(
        "_retrieval_pipeline_under_test", module_path
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(module)
    return module


pipeline_module = _load_pipeline_module()
RetrievalPipeline = pipeline_module.RetrievalPipeline


def _result(result_id: str, source: str, origin: str) -> SearchResult:
    return SearchResult(
        id=result_id,
        content=f"Content from {source}",
        section_title="Test section",
        source=source,
        score=1.0,
        metadata={"origin": origin},
    )


class _PassThroughReranker:
    async def rerank_async(
        self,
        query: str,
        candidates: list[SearchResult],
        top_n: int,
    ) -> list[SearchResult]:
        del query
        return [replace(item, score=0.9) for item in candidates[:top_n]]


def _build_pipeline(hybrid_searcher: object, web_searcher: object) -> RetrievalPipeline:
    pipeline = RetrievalPipeline.__new__(RetrievalPipeline)
    pipeline._searcher = hybrid_searcher
    pipeline._web_searcher = web_searcher
    pipeline._reranker = _PassThroughReranker()
    pipeline._default_top_k = 5
    pipeline._rerank_top_n = 5
    pipeline._rerank_score_threshold = 0.0
    pipeline._search_multiplier = 1
    pipeline._rerank_candidate_multiplier = 2
    return pipeline


def test_web_and_hybrid_search_run_in_parallel(monkeypatch) -> None:
    both_started = asyncio.Event()
    started: set[str] = set()

    async def wait_for_other_branch(branch: str) -> None:
        started.add(branch)
        if len(started) == 2:
            both_started.set()
        await asyncio.wait_for(both_started.wait(), timeout=0.5)

    class HybridSearcher:
        async def search_async(self, **kwargs) -> list[SearchResult]:
            del kwargs
            await wait_for_other_branch("hybrid")
            return [_result("internal-1", "lecture.md", "internal")]

    class WebSearcher:
        async def search_async(self, **kwargs) -> list[SearchResult]:
            del kwargs
            await wait_for_other_branch("web")
            return [_result("https://example.com", "https://example.com", "web")]

    async def fake_transform(query: str, strategy: str) -> list[str]:
        del strategy
        return [query]

    monkeypatch.setattr(pipeline_module, "transform_query_async", fake_transform)
    pipeline = _build_pipeline(HybridSearcher(), WebSearcher())
    profile = SimpleNamespace(student_id="test", get_ability_level=lambda: None)

    results = asyncio.run(pipeline.retrieve_async("parallel query", profile))

    assert started == {"hybrid", "web"}
    assert {result.metadata["origin"] for result in results} == {"internal", "web"}


def test_web_search_failure_falls_back_to_hybrid(monkeypatch) -> None:
    class HybridSearcher:
        async def search_async(self, **kwargs) -> list[SearchResult]:
            del kwargs
            return [_result("internal-1", "lecture.md", "internal")]

    class FailingWebSearcher:
        async def search_async(self, **kwargs) -> list[SearchResult]:
            del kwargs
            raise RuntimeError("Tavily unavailable")

    async def fake_transform(query: str, strategy: str) -> list[str]:
        del strategy
        return [query]

    monkeypatch.setattr(pipeline_module, "transform_query_async", fake_transform)
    pipeline = _build_pipeline(HybridSearcher(), FailingWebSearcher())
    profile = SimpleNamespace(student_id="test", get_ability_level=lambda: None)

    results = asyncio.run(pipeline.retrieve_async("fallback query", profile))

    assert [result.id for result in results] == ["internal-1"]

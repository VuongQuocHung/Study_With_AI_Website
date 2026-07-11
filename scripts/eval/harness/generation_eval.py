"""Step 5 — Generation / end-to-end evaluation (and the raw signals for Step 7).

For each answerable item:
    1. retrieve context (child chunks),
    2. generate an answer with the REAL GenerationPipeline (streaming) while
       timing TTFT + total latency and counting tokens (→ Step 7),
    3. score it with the LLM judge (correctness, faithfulness, VN fluency) and
       the REAL deterministic citation validator.

North Star: Answer Correctness ≥ 4.0/5. Guardrails: Faithfulness ≥ 0.90,
Citation Validity ≥ 0.95, VN Fluency ≥ 4.0/5.
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

from . import common
from .judges import Judge
from .retrievers import Retriever, build_retriever

common.bootstrap()

TOP_K = 5  # matches settings.retrieval_top_k
GEN_MODEL_DEFAULT = "gpt-4o-mini"


def _search_results(chunk_ids: list[str], corpus: common.Corpus) -> list[Any]:
    """Build real SearchResult objects (numbered context) from retrieved ids."""
    from src.modules.content.models.schemas import SearchResult

    out = []
    for cid in chunk_ids:
        rec = corpus.by_id.get(cid)
        if not rec:
            continue
        out.append(
            SearchResult(
                id=cid,
                content=rec.get("content", ""),
                section_title=rec.get("section_title", ""),
                source=rec.get("source_file", ""),
                score=0.0,
                metadata={"subject": rec.get("subject", "")},
            )
        )
    return out


def _numbered_context(chunks: list[Any]) -> str:
    return "\n\n".join(f"[{i}] {c.content}" for i, c in enumerate(chunks, start=1))


async def _generate_streaming(pipeline: Any, question: str, chunks: list[Any],
                              profile: Any) -> tuple[str, float, float]:
    """Return (answer, ttft_ms, total_ms) from the real streaming pipeline."""
    start = time.perf_counter()
    ttft_ms: float | None = None
    parts: list[str] = []
    async for token in pipeline.generate_answer_stream(question, chunks, profile):
        if ttft_ms is None:
            ttft_ms = (time.perf_counter() - start) * 1000.0
        parts.append(token)
    total_ms = (time.perf_counter() - start) * 1000.0
    return "".join(parts), (ttft_ms if ttft_ms is not None else total_ms), total_ms


async def _run_async(
    retriever: Retriever, judge_model: str, gen_model: str, limit: int | None
) -> dict[str, Any]:
    from src.modules.content.generation.generation_pipeline import GenerationPipeline
    from src.modules.content.guardrails.citation_validator import validate_citations
    from src.modules.content.student.profile import StudentProfile

    corpus = common.load_corpus()
    pipeline = GenerationPipeline()
    profile = StudentProfile("eval_bot")
    judge = Judge(model=judge_model)

    items = common.load_answerable()
    if limit:
        items = items[:limit]

    per_item: list[dict[str, Any]] = []
    try:
        await _fill_generation(
            items, retriever, corpus, pipeline, profile, judge,
            validate_citations, gen_model, per_item
        )
    finally:
        await judge.aclose()
        await common.aclose_shared_clients()

    return _aggregate(per_item, judge, gen_model)


async def _fill_generation(items, retriever, corpus, pipeline, profile, judge,
                           validate_citations, gen_model, per_item) -> None:
    for it in items:
        ranked = retriever.retrieve(it["question"], top_k=TOP_K)
        chunks = _search_results([cid for cid, _ in ranked], corpus)
        context_text = _numbered_context(chunks)

        answer, ttft_ms, total_ms = await _generate_streaming(
            pipeline, it["question"], chunks, profile
        )

        correctness = await judge.answer_correctness(
            it["question"], it.get("reference_answer", ""), answer
        )
        faith = await judge.faithfulness(answer, context_text)
        fluency = await judge.vietnamese_fluency(answer)
        citation = validate_citations(answer, chunks)

        # Token accounting for cost (prompt = context+question proxy, out = answer).
        in_tok = common.count_tokens(context_text + it["question"], gen_model)
        out_tok = common.count_tokens(answer, gen_model)

        per_item.append(
            {
                "id": it["id"],
                "subject": it.get("subject"),
                "source": it.get("source", "gold"),
                "answer": answer,
                "n_context_chunks": len(chunks),
                "correctness": correctness,
                "faithfulness": faith,
                "fluency": fluency,
                "citation": {
                    "valid": citation.valid,
                    "cited": sorted(citation.cited_numbers),
                    "invalid": sorted(citation.invalid_numbers),
                },
                "latency_ms": {"ttft": round(ttft_ms, 1), "total": round(total_ms, 1)},
                "tokens": {"in": in_tok, "out": out_tok},
                "cost_usd": round(common.estimate_cost_usd(gen_model, in_tok, out_tok), 6),
            }
        )
        print(f"  [gen] {it['id']:>12}  correctness="
              f"{(correctness or {}).get('correctness', '?')}  "
              f"faith={(faith or {}).get('faithfulness', '?')}  "
              f"ttft={ttft_ms:.0f}ms")


def _aggregate(per_item: list[dict[str, Any]], judge: Judge, gen_model: str
               ) -> dict[str, Any]:
    def sub(field: str, key: str) -> float | None:
        return common.mean(
            (r[field] or {}).get(key) for r in per_item if r.get(field)
        )

    citation_validity = common.mean(
        1.0 if r["citation"]["valid"] else 0.0 for r in per_item
    )
    total_cost = sum(r["cost_usd"] for r in per_item)
    aggregate = {
        "answer_correctness": sub("correctness", "correctness"),
        "accuracy": sub("correctness", "accuracy"),
        "completeness": sub("correctness", "completeness"),
        "answer_relevancy": sub("correctness", "relevancy"),
        "faithfulness": sub("faithfulness", "faithfulness"),
        "vietnamese_fluency": sub("fluency", "fluency"),
        "citation_validity": citation_validity,
    }
    latency = {
        "ttft_ms_mean": common.mean(r["latency_ms"]["ttft"] for r in per_item),
        "total_ms_mean": common.mean(r["latency_ms"]["total"] for r in per_item),
        "total_ms_p95": _p95([r["latency_ms"]["total"] for r in per_item]),
    }
    cost = {
        "gen_model": gen_model,
        "judge_model": judge.model,
        "gen_cost_usd_total": round(total_cost, 6),
        "gen_cost_usd_per_item": round(total_cost / len(per_item), 6) if per_item else 0,
        "judge_cost_usd_total": round(
            common.estimate_cost_usd(judge.model, judge.in_tokens, judge.out_tokens), 6
        ),
    }
    return {
        "step": 5,
        "name": "generation",
        "n_items": len(per_item),
        "aggregate": aggregate,
        "latency": latency,
        "cost": cost,
        "targets": {
            "answer_correctness": 4.0,
            "faithfulness": 0.90,
            "citation_validity": 0.95,
            "vietnamese_fluency": 4.0,
        },
        "per_item": per_item,
    }


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    idx = min(len(s) - 1, int(round(0.95 * (len(s) - 1))))
    return s[idx]


def run(
    retriever: Retriever | None = None,
    prefer: str = "auto",
    judge_model: str = "gpt-4o-mini",
    gen_model: str = GEN_MODEL_DEFAULT,
    limit: int | None = None,
) -> dict[str, Any]:
    if not common.has_openai_key():
        raise RuntimeError("Step 5 needs OPENAI_API_KEY (generation + judge).")
    retriever = retriever or build_retriever(prefer)
    return asyncio.run(_run_async(retriever, judge_model, gen_model, limit))


def save(result: dict[str, Any], results_dir: Path | None = None) -> Path:
    out = (results_dir or common.RESULTS_DIR) / "step5_generation.json"
    common.write_json(out, result)
    return out

"""Step 7 — Latency & cost.

Most signals are produced during Step 5 (real streaming TTFT, total latency, and
per-item token cost). This step aggregates them against the targets and adds a
standalone retrieval-latency measurement (offline, no API cost).

Targets: TTFT < 1.5 s, Total < 3 s, cost tracked against budget.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from . import common
from .retrievers import Retriever, build_retriever


def _measure_retrieval_latency(
    retriever: Retriever, limit: int | None = 20
) -> dict[str, Any]:
    items = [it for it in common.load_answerable() if it.get("question")]
    if limit:
        items = items[:limit]
    times: list[float] = []
    for it in items:
        t0 = time.perf_counter()
        retriever.retrieve(it["question"], top_k=5)
        times.append((time.perf_counter() - t0) * 1000.0)
    return {
        "backend": retriever.name,
        "n": len(times),
        "ms_mean": common.mean(times),
        "ms_p95": _p95(times),
    }


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]


def run(
    step5_result: dict[str, Any] | None = None,
    retriever: Retriever | None = None,
    prefer: str = "auto",
    measure_retrieval: bool = True,
) -> dict[str, Any]:
    # Reuse Step 5 output if present on disk and not passed in.
    if step5_result is None:
        p = common.RESULTS_DIR / "step5_generation.json"
        if p.is_file():
            step5_result = common.read_json(p)

    generation_latency = None
    generation_cost = None
    if step5_result:
        generation_latency = step5_result.get("latency")
        generation_cost = step5_result.get("cost")

    retrieval_latency = None
    if measure_retrieval:
        retriever = retriever or build_retriever(prefer)
        retrieval_latency = _measure_retrieval_latency(retriever)

    # End-to-end estimate (retrieval + generation) where both are available.
    ttft = (generation_latency or {}).get("ttft_ms_mean")
    total = (generation_latency or {}).get("total_ms_mean")
    result = {
        "step": 7,
        "name": "cost_latency",
        "retrieval_latency": retrieval_latency,
        "generation_latency": generation_latency,
        "cost": generation_cost,
        "targets": {"ttft_ms": 1500, "total_ms": 3000},
        "pass": {
            "ttft": (ttft is not None and ttft < 1500),
            "total": (total is not None and total < 3000),
        },
        "notes": (
            "TTFT/total are real streaming measurements from Step 5. Cost is a "
            "token-based estimate (see PRICE_PER_1M in common.py); reranker cost "
            "is 0 when the BM25-only backend is used."
        ),
    }
    return result


def save(result: dict[str, Any], results_dir: Path | None = None) -> Path:
    out = (results_dir or common.RESULTS_DIR) / "step7_cost_latency.json"
    common.write_json(out, result)
    return out

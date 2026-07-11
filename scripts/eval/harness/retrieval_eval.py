"""Step 4 — Retrieval evaluation.

For every answerable item we run the retriever, then score the ranked child-chunk
ids against the gold `ground_truth_chunk_ids` with standard IR metrics:

    Hit@k, Recall@k, Precision@k  (k = 5, 10, 20)
    MRR, MAP, nDCG@10

Targets (README §6): Recall@10 ≥ 0.85, nDCG@10 ≥ 0.75.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from . import common
from .retrievers import Retriever, build_retriever

K_VALUES = (5, 10, 20)
MAX_K = max(K_VALUES)
NDCG_K = 10


# ── Per-query metrics ────────────────────────────────────────────────────────
def _hit_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    return 1.0 if any(cid in relevant for cid in ranked[:k]) else 0.0


def _recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    found = sum(1 for cid in ranked[:k] if cid in relevant)
    return found / len(relevant)


def _precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if k == 0:
        return 0.0
    found = sum(1 for cid in ranked[:k] if cid in relevant)
    return found / k


def _reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    for i, cid in enumerate(ranked, start=1):
        if cid in relevant:
            return 1.0 / i
    return 0.0


def _average_precision(ranked: list[str], relevant: set[str]) -> float:
    if not relevant:
        return 0.0
    hits = 0
    score = 0.0
    for i, cid in enumerate(ranked, start=1):
        if cid in relevant:
            hits += 1
            score += hits / i
    return score / len(relevant)


def _ndcg_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    dcg = 0.0
    for i, cid in enumerate(ranked[:k], start=1):
        if cid in relevant:
            dcg += 1.0 / math.log2(i + 1)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(i + 1) for i in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def score_query(ranked: list[str], relevant: set[str]) -> dict[str, float]:
    row: dict[str, float] = {}
    for k in K_VALUES:
        row[f"hit@{k}"] = _hit_at_k(ranked, relevant, k)
        row[f"recall@{k}"] = _recall_at_k(ranked, relevant, k)
        row[f"precision@{k}"] = _precision_at_k(ranked, relevant, k)
    row["mrr"] = _reciprocal_rank(ranked, relevant)
    row["map"] = _average_precision(ranked, relevant)
    row[f"ndcg@{NDCG_K}"] = _ndcg_at_k(ranked, relevant, NDCG_K)
    return row


# ── Runner ───────────────────────────────────────────────────────────────────
def run(
    retriever: Retriever | None = None,
    prefer: str = "auto",
    limit: int | None = None,
) -> dict[str, Any]:
    retriever = retriever or build_retriever(prefer)
    items = common.load_answerable()
    items = [it for it in items if it.get("ground_truth_chunk_ids")]
    if limit:
        items = items[:limit]

    per_item: list[dict[str, Any]] = []
    for it in items:
        relevant = set(it["ground_truth_chunk_ids"])
        ranked_pairs = retriever.retrieve(it["question"], top_k=MAX_K)
        ranked_ids = [cid for cid, _ in ranked_pairs]
        metrics = score_query(ranked_ids, relevant)
        per_item.append(
            {
                "id": it["id"],
                "subject": it.get("subject"),
                "source": it.get("source", "gold"),
                "n_relevant": len(relevant),
                "retrieved": ranked_ids,
                "metrics": metrics,
            }
        )

    metric_keys = list(per_item[0]["metrics"].keys()) if per_item else []
    aggregate = {
        key: common.mean(r["metrics"][key] for r in per_item) for key in metric_keys
    }

    # Per-subject slice (diagnostic — remember the corpus is partially mislabeled).
    subjects = sorted({r["subject"] for r in per_item if r["subject"]})
    by_subject = {
        subj: {
            key: common.mean(
                r["metrics"][key] for r in per_item if r["subject"] == subj
            )
            for key in metric_keys
        }
        for subj in subjects
    }

    result = {
        "step": 4,
        "name": "retrieval",
        "backend": retriever.name,
        "n_items": len(per_item),
        "k_values": list(K_VALUES),
        "aggregate": aggregate,
        "by_subject": by_subject,
        "targets": {"recall@10": 0.85, "ndcg@10": 0.75},
        "per_item": per_item,
        "notes": (
            "Metrics computed against gold child-chunk labels. If backend is "
            "'bm25' these are a LOWER BOUND on the deployed hybrid+rerank system."
        ),
    }
    return result


def save(result: dict[str, Any], results_dir: Path | None = None) -> Path:
    out = (results_dir or common.RESULTS_DIR) / "step4_retrieval.json"
    common.write_json(out, result)
    return out

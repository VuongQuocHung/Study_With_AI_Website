"""Reciprocal Rank Fusion (RRF) — gộp nhiều ranked lists thành một.

Thuật toán RRF được giới thiệu bởi Cormack et al. (2009).
Công thức:  score(doc) = Σ  1 / (k + rank_i(doc))
            với rank_i(doc) = vị trí của doc trong list thứ i (1-indexed).

Ưu điểm so với weighted sum:
    - Không cần biết scale của score gốc (semantic score ∈ [0,1] vs BM25 ∈ [0,∞]).
    - Không cần tuning trọng số giữa các retriever.
    - Hoạt động ổn định với mọi số lượng ranked lists.
"""

from __future__ import annotations

import logging
from dataclasses import replace

from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import SearchResult

logger = get_logger(__name__)


def rrf_fusion(
    ranked_lists: list[list[SearchResult]], k: int = 60
) -> list[SearchResult]:
    """Gộp nhiều danh sách kết quả có xếp hạng thành một danh sách duy nhất.

    Công thức: score(doc) = tổng của 1 / (k + vị_trí_của_doc_trong_list_i)
    với k=60 là hằng số làm mịn, giúp giảm ảnh hưởng của thứ hạng đầu.

    VD:
        List semantic: [doc_A hạng 1, doc_B hạng 2]
        List BM25:     [doc_B hạng 1, doc_A hạng 2]
        Sau RRF: cả doc_A và doc_B đều có điểm cao, sắp xếp lại theo RRF score.

    Tại sao dùng RRF: Đơn giản, không cần tuning nhiều,
    hoạt động tốt hơn weighted sum trong hầu hết trường hợp.

    Args:
        ranked_lists: Mỗi list con là kết quả từ một retriever, đã có thứ tự.
                      VD: [semantic_results, bm25_results].
        k: Hằng số làm mịn (mặc định 60, hiếm khi cần thay đổi).

    Returns:
        Một list duy nhất đã được sắp xếp theo RRF score giảm dần.
        Score trong mỗi SearchResult được cập nhật thành RRF score.
    """
    # ── Bước 1: Tích lũy RRF score cho mỗi document ──────────────────
    # Dict: doc_id → RRF score tích lũy
    rrf_scores: dict[str, float] = {}
    # Dict: doc_id → SearchResult gốc (giữ bản đầu tiên gặp)
    doc_map: dict[str, SearchResult] = {}

    for ranked_list in ranked_lists:
        for rank, result in enumerate(ranked_list, start=1):
            # Công thức RRF: 1 / (k + rank)
            rrf_score = 1.0 / (k + rank)

            # Cộng dồn score nếu doc xuất hiện trong nhiều list
            rrf_scores[result.id] = rrf_scores.get(result.id, 0.0) + rrf_score

            # Lưu SearchResult gốc (chỉ lần đầu gặp)
            if result.id not in doc_map:
                doc_map[result.id] = result

    # ── Bước 2: Sắp xếp theo RRF score giảm dần ─────────────────────
    sorted_ids = sorted(rrf_scores, key=rrf_scores.get, reverse=True)

    # ── Bước 3: Tạo danh sách kết quả với score đã cập nhật ─────────
    fused_results: list[SearchResult] = []

    for doc_id in sorted_ids:
        original = doc_map[doc_id]
        # Cập nhật score thành RRF score (dùng dataclass replace)
        updated = replace(original, score=rrf_scores[doc_id])
        fused_results.append(updated)

    logger.debug(
        "RRF fusion done | input_lists=%d | unique_docs=%d | "
        "top_rrf_score=%.6f",
        len(ranked_lists),
        len(fused_results),
        fused_results[0].score if fused_results else 0.0,
    )

    return fused_results

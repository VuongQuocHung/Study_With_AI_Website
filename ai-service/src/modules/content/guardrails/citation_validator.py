"""Citation validation — kiểm trích dẫn trong câu trả lời QA (DETERMINISTIC).

Model đôi khi bịa số chunk (vd viết [7] trong khi chỉ có 5 chunk) hoặc trích dẫn
nguồn không tồn tại. Đây là dạng hallucination về NGUỒN, bắt được hoàn toàn bằng
so khớp chuỗi/số — KHÔNG cần LLM call, ~0ms, không tốn quota, không false positive.

Đây là "grounding check phiên bản rẻ": không kiểm nội dung có đúng không, nhưng
bắt được việc trích dẫn tới chunk không tồn tại.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.modules.content.models.schemas import SearchResult

# Bắt các trích dẫn dạng [1], [12]... trong câu trả lời.
_CITATION_PATTERN = re.compile(r"\[(\d+)\]")


@dataclass(slots=True)
class CitationCheck:
    """Kết quả kiểm trích dẫn.

    Attributes:
        valid: True nếu mọi số trích dẫn đều nằm trong phạm vi chunk thật.
        cited_numbers: Tập số chunk được trích dẫn trong câu trả lời.
        invalid_numbers: Các số trích dẫn KHÔNG tồn tại (bịa, ngoài phạm vi).
    """

    valid: bool
    cited_numbers: set[int] = field(default_factory=set)
    invalid_numbers: set[int] = field(default_factory=set)


def validate_citations(answer: str, chunks: list[SearchResult]) -> CitationCheck:
    """Kiểm mọi số trích dẫn [n] trong câu trả lời có khớp số chunk thật không.

    Args:
        answer: Câu trả lời đầy đủ (Markdown) từ model.
        chunks: Các chunk đã đưa vào context, đánh số 1..N theo prompt.

    Returns:
        CitationCheck. valid=False nếu có số trích dẫn nằm ngoài [1, N].
    """
    n_chunks = len(chunks)

    # Lấy toàn bộ số trong ngoặc vuông. Loại số 0 (không có chunk [0]).
    cited: set[int] = {
        int(m.group(1)) for m in _CITATION_PATTERN.finditer(answer)
    }
    cited.discard(0)

    # Số hợp lệ phải nằm trong [1, n_chunks]. Ngoài phạm vi = bịa.
    invalid = {c for c in cited if c > n_chunks}

    return CitationCheck(
        valid=not invalid,
        cited_numbers=cited,
        invalid_numbers=invalid,
    )

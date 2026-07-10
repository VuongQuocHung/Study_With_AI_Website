"""Công thức BKT thuần cho từng topic.

Module này chỉ giữ phần toán học của Bayesian Knowledge Tracing. Nó không
biết gì về MongoDB, FastAPI hay cấu trúc collection. Nhờ vậy việc test và
tái sử dụng công thức đơn giản hơn: truyền vào xác suất hiện tại, tham số
BKT và quan sát đúng/sai, nhận lại xác suất mới.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, log
from typing import Literal


MasteryLevel = Literal["weak", "average", "good", "very_good", "excellent"]


@dataclass(frozen=True)
class BKTParams:
    """Bộ 4 tham số BKT dùng để cập nhật một topic.

    Thuộc tính:
        p_init: Xác suất ban đầu rằng sinh viên đã biết topic.
        p_transit: Xác suất sinh viên học được topic sau một quan sát.
        p_slip: Xác suất trả lời sai dù thật sự đã biết.
        p_guess: Xác suất trả lời đúng dù chưa thật sự biết.

    Tên trường khớp với document trong MongoDB (`bkt.p_init`,
    `bkt.p_transit`, `bkt.p_slip`, `bkt.p_guess`) để giảm mapping thừa.
    """

    p_init: float = 0.2
    p_transit: float = 0.25
    p_slip: float = 0.08
    p_guess: float = 0.25

    def __post_init__(self) -> None:
        """Ép các tham số về khoảng xác suất hợp lệ [0, 1]."""
        object.__setattr__(self, "p_init", _clamp_probability(self.p_init))
        object.__setattr__(self, "p_transit", _clamp_probability(self.p_transit))
        object.__setattr__(self, "p_slip", _clamp_probability(self.p_slip))
        object.__setattr__(self, "p_guess", _clamp_probability(self.p_guess))


def _clamp_probability(value: float) -> float:
    """Đưa một giá trị bất kỳ về khoảng xác suất [0, 1]."""
    return max(0.0, min(1.0, float(value)))


def update_p_know(p_know: float, is_correct: bool, params: BKTParams) -> float:
    """Cập nhật xác suất biết topic sau một quan sát đúng/sai.

    Quy trình BKT gồm 2 bước:
    1. Dùng Bayes để tính xác suất sinh viên thật sự biết topic sau khi thấy
       kết quả đúng/sai.
    2. Áp dụng `p_transit` để phản ánh khả năng sinh viên học thêm sau lượt
       làm bài đó.

    Args:
        p_know: Xác suất biết topic trước quan sát hiện tại.
        is_correct: True nếu câu trả lời đúng, False nếu sai hoặc bỏ qua.
        params: Bộ tham số BKT của topic.

    Returns:
        Xác suất biết topic mới, luôn nằm trong khoảng [0, 1].
    """
    p_know = _clamp_probability(p_know)

    if is_correct:
        evidence = p_know * (1 - params.p_slip) + (1 - p_know) * params.p_guess
        posterior = (p_know * (1 - params.p_slip)) / max(evidence, 1e-12)
    else:
        evidence = p_know * params.p_slip + (1 - p_know) * (1 - params.p_guess)
        posterior = (p_know * params.p_slip) / max(evidence, 1e-12)

    next_p_know = posterior + (1 - posterior) * params.p_transit
    return _clamp_probability(next_p_know)


def update_p_know_batch(
    p_know: float,
    observations: list[bool],
    params: BKTParams,
) -> float:
    """Cập nhật BKT một lần cho cả batch quan sát của cùng một attempt.

    Khác với `update_p_know`, hàm này gom toàn bộ đúng/sai trong một lần nộp
    bài thành một likelihood chung, rồi chỉ áp dụng `p_transit` đúng một lần.
    Cách này tránh hiện tượng thứ tự câu hỏi làm `p_know` nhảy mạnh, ví dụ
    nhiều câu sai trước và một câu đúng ở cuối quiz.
    """
    p_know = _clamp_probability(p_know)
    if not observations:
        return p_know

    log_likelihood_known = 0.0
    log_likelihood_unknown = 0.0

    for is_correct in observations:
        if is_correct:
            log_likelihood_known += log(max(1 - params.p_slip, 1e-12))
            log_likelihood_unknown += log(max(params.p_guess, 1e-12))
        else:
            log_likelihood_known += log(max(params.p_slip, 1e-12))
            log_likelihood_unknown += log(max(1 - params.p_guess, 1e-12))

    known_term = log(max(p_know, 1e-12)) + log_likelihood_known
    unknown_term = log(max(1 - p_know, 1e-12)) + log_likelihood_unknown
    normalizer = max(known_term, unknown_term)
    known_weight = exp(known_term - normalizer)
    unknown_weight = exp(unknown_term - normalizer)
    posterior = known_weight / max(known_weight + unknown_weight, 1e-12)

    next_p_know = posterior + (1 - posterior) * params.p_transit
    return _clamp_probability(next_p_know)


def mastery_level_for(p_know: float) -> MasteryLevel:
    """Đổi `p_know` thành mastery_level đúng taxonomy của hệ thống.

    Ngưỡng:
        weak: p_know < 0.4
        average: 0.4 <= p_know < 0.6
        good: 0.6 <= p_know < 0.75
        very_good: 0.75 <= p_know < 0.9
        excellent: p_know >= 0.9
    """
    p_know = _clamp_probability(p_know)
    if p_know < 0.4:
        return "weak"
    if p_know < 0.6:
        return "average"
    if p_know < 0.75:
        return "good"
    if p_know < 0.9:
        return "very_good"
    return "excellent"


def is_review_optional_for(level: MasteryLevel) -> bool:
    """Cho biết topic có nên bị ép ôn hay chỉ gợi ý ôn thêm.

    Theo rule hiện tại, `weak`, `average`, `good` vẫn cần được ưu tiên ôn.
    `very_good` và `excellent` có thể xem là optional.
    """
    return level in {"very_good", "excellent"}

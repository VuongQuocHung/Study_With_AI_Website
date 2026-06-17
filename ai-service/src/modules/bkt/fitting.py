"""Ước lượng tham số BKT từ dữ liệu lịch sử trả lời.

Module này ước lượng bốn tham số P(L₀), P(T), P(G), P(S) dựa trên các chuỗi
đúng/sai đã quan sát. Ý tưởng chính là dùng thuật toán cực đại hóa kỳ vọng
(Expectation-Maximization, EM): bước E ước lượng trạng thái kiến thức ẩn của
sinh viên, còn bước M cập nhật tham số sao cho phù hợp hơn với dữ liệu.
"""

from typing import List, Tuple

from src.modules.bkt.model import BKTParams


def fit_parameters(
    response_sequences: List[List[bool]],
    max_iter: int = 100,
    tol: float = 1e-4,
) -> BKTParams:
    """Ước lượng tham số BKT bằng thuật toán EM.

    `response_sequences` là tập dữ liệu lịch sử, trong đó mỗi chuỗi thường
    đại diện cho các lần làm bài của một sinh viên trên cùng một kỹ năng.
    Phần tử `True` nghĩa là trả lời đúng, `False` nghĩa là trả lời sai.

    Thuật toán bắt đầu từ một bộ tham số mặc định, sau đó lặp hai bước. Bước
    E tính kỳ vọng về trạng thái biết/chưa biết tại từng thời điểm. Bước M
    dùng các thống kê kỳ vọng đó để cập nhật `p_init`, `p_learn`, `p_guess`
    và `p_slip`. Vòng lặp dừng khi tổng thay đổi tham số nhỏ hơn `tol` hoặc
    đạt `max_iter`.

    Tham số:
        response_sequences: Danh sách các chuỗi trả lời của sinh viên. Mỗi
            chuỗi là danh sách boolean đúng/sai theo thứ tự thời gian.
        max_iter: Số vòng lặp EM tối đa.
        tol: Ngưỡng hội tụ. Giá trị càng nhỏ thì quá trình ước lượng càng
            chặt nhưng có thể cần nhiều vòng lặp hơn.

    Trả về:
        `BKTParams` đã được ước lượng từ dữ liệu đầu vào.
    """
    # Bộ tham số khởi tạo
    params = BKTParams(p_init=0.1, p_learn=0.2, p_guess=0.25, p_slip=0.1)

    for iteration in range(max_iter):
        old_params = BKTParams(
            p_init=params.p_init,
            p_learn=params.p_learn,
            p_guess=params.p_guess,
            p_slip=params.p_slip,
        )

        # ── Bước E: tính kỳ vọng cho các trạng thái ẩn ──
        sum_init_known = 0.0
        sum_transition = 0.0
        sum_transition_opp = 0.0  # số cơ hội chuyển sang trạng thái đã biết
        sum_guess = 0.0
        sum_guess_opp = 0.0
        sum_slip = 0.0
        sum_slip_opp = 0.0
        n_sequences = len(response_sequences)

        for responses in response_sequences:
            if len(responses) == 0:
                continue

            # Lượt truyền xuôi: tính P(L_t) tại từng bước
            p_l = params.p_init
            p_ls: List[float] = [p_l]

            for obs in responses:
                # Hậu nghiệm
                if obs:
                    p_correct = p_l * (1 - params.p_slip) + (1 - p_l) * params.p_guess
                    p_l_post = (p_l * (1 - params.p_slip)) / max(p_correct, 1e-10)
                else:
                    p_wrong = p_l * params.p_slip + (1 - p_l) * (1 - params.p_guess)
                    p_l_post = (p_l * params.p_slip) / max(p_wrong, 1e-10)

                # Chuyển trạng thái học được
                p_l = p_l_post + (1 - p_l_post) * params.p_learn
                p_ls.append(p_l)

            # ── Tích lũy các thống kê đủ ──
            sum_init_known += p_ls[0]

            for t, obs in enumerate(responses):
                p_l_t = p_ls[t]
                p_not_l_t = 1 - p_l_t

                # Thống kê đoán đúng khi chưa biết
                if obs:
                    sum_guess += p_not_l_t * params.p_guess
                sum_guess_opp += p_not_l_t

                # Thống kê trả lời sai dù đã biết
                if not obs:
                    sum_slip += p_l_t * params.p_slip
                sum_slip_opp += p_l_t

                # Thống kê chuyển trạng thái học được
                if t < len(responses) - 1:
                    sum_transition += p_not_l_t * params.p_learn
                    sum_transition_opp += p_not_l_t

        # ── Bước M: cập nhật tham số ──
        if n_sequences > 0:
            params.p_init = sum_init_known / n_sequences

        if sum_guess_opp > 1e-10:
            params.p_guess = sum_guess / sum_guess_opp

        if sum_slip_opp > 1e-10:
            params.p_slip = sum_slip / sum_slip_opp

        if sum_transition_opp > 1e-10:
            params.p_learn = sum_transition / sum_transition_opp

        # Ép tham số về khoảng hợp lệ
        params.__post_init__()

        # ── Kiểm tra hội tụ ──
        delta = (
            abs(params.p_init - old_params.p_init)
            + abs(params.p_learn - old_params.p_learn)
            + abs(params.p_guess - old_params.p_guess)
            + abs(params.p_slip - old_params.p_slip)
        )
        if delta < tol:
            break

    return params


def validate_params(params: BKTParams) -> Tuple[bool, List[str]]:
    """Kiểm tra các ràng buộc và dấu hiệu bất thường của tham số BKT.

    Ràng buộc quan trọng nhất là P(G) + P(S) < 1. Nếu tổng này lớn hơn hoặc
    bằng 1, mô hình rất khó phân biệt giữa "đoán đúng khi chưa biết" và
    "làm sai dù đã biết", khiến tham số kém định danh. Hàm cũng cảnh báo khi
    xác suất đoán, xác suất slip hoặc xác suất học nằm ở vùng bất thường so
    với kỳ vọng thông thường của BKT.

    Tham số:
        params: Bộ tham số BKT cần kiểm tra.

    Trả về:
        Tuple `(is_valid, warnings)`, trong đó `is_valid` là `True` nếu không
        có cảnh báo nào, còn `warnings` là danh sách thông điệp mô tả vấn đề
        cần xem xét.
    """
    warnings = []

    if params.p_guess + params.p_slip >= 1.0:
        warnings.append("P(G) + P(S) >= 1: mô hình không định danh tốt")

    if params.p_guess > 0.5:
        warnings.append(f"P(G) = {params.p_guess:.2f} cao bất thường (> 0.5)")

    if params.p_slip > 0.4:
        warnings.append(f"P(S) = {params.p_slip:.2f} cao bất thường (> 0.4)")

    if params.p_learn < 0.01:
        warnings.append(
            f"P(T) = {params.p_learn:.3f} rất thấp - sinh viên có thể chưa học được"
        )

    return len(warnings) == 0, warnings

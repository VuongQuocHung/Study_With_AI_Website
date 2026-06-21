"""Mô hình BKT - Theo dõi kiến thức Bayes.

Theo dõi xác suất thành thạo P(L) của sinh viên cho từng kỹ năng,
cập nhật theo suy luận Bayes sau mỗi lần trả lời câu hỏi.

4 tham số BKT cho mỗi kỹ năng:
- P(L₀): Xác suất đã biết ban đầu
- P(T):  Xác suất học được sau mỗi lần thực hành
- P(G):  Xác suất đoán đúng dù chưa biết
- P(S):  Xác suất trả lời sai dù đã biết
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class BKTParams:
    """Bộ tham số BKT dùng cho một kỹ năng hoặc một chủ đề học tập.

    Mỗi kỹ năng trong BKT được mô tả bằng bốn xác suất cốt lõi:
    `p_init` là niềm tin ban đầu rằng sinh viên đã biết kỹ năng trước khi
    làm bài; `p_learn` là xác suất sinh viên học được kỹ năng sau một lượt
    thực hành; `p_guess` là xác suất trả lời đúng dù chưa thật sự biết; và
    `p_slip` là xác suất trả lời sai dù đã nắm kỹ năng.

    Các giá trị đều là xác suất nên phải nằm trong đoạn [0, 1]. Sau khi
    khởi tạo, `__post_init__` sẽ tự động ép các giá trị vượt biên về khoảng
    hợp lệ để tránh làm hỏng công thức cập nhật Bayes.
    """
    p_init: float = 0.1    # P(L₀) — kiến thức ban đầu
    p_learn: float = 0.2   # P(T)  — tốc độ học/chuyển trạng thái
    p_guess: float = 0.25  # P(G)  — xác suất đoán đúng
    p_slip: float = 0.1    # P(S)  — xác suất trượt/sai dù đã biết

    def __post_init__(self):
        """Ép toàn bộ tham số về khoảng xác suất hợp lệ [0, 1].

        Hàm này giúp lớp an toàn hơn khi tham số được đọc từ JSON, truyền từ
        API, hoặc sinh ra từ quá trình ước lượng bằng dữ liệu lịch sử. Nếu
        một giá trị nhỏ hơn 0 thì được đưa về 0; nếu lớn hơn 1 thì được đưa
        về 1.
        """
        self.p_init = max(0.0, min(1.0, self.p_init))
        self.p_learn = max(0.0, min(1.0, self.p_learn))
        self.p_guess = max(0.0, min(1.0, self.p_guess))
        self.p_slip = max(0.0, min(1.0, self.p_slip))


@dataclass
class SkillState:
    """Trạng thái BKT hiện tại của một cặp sinh viên - kỹ năng.

    `SkillState` lưu phần động của quá trình theo dõi: xác suất thành thạo
    hiện tại, số lần đã làm, số lần đúng và lịch sử đúng/sai. Trạng thái này
    được cập nhật sau từng quan sát, còn các tham số xác suất cố định hơn
    được đặt trong `BKTParams`.

    `last_reviewed_at` phục vụ riêng cho rule "staleness" ở tầng FSRS bridge:
    BKT không tự suy giảm P(L) theo thời gian (chỉ đổi khi có quan sát mới),
    nên một topic "Thành thạo" lâu ngày không động tới vẫn báo P(L) cao như
    cũ dù người học có thể đã quên. Mốc thời gian này giúp phát hiện trường
    hợp đó mà không cần thay đổi công thức Bayes của BKT.
    """
    skill_id: str
    p_mastery: float = 0.1   # P(L_t) hiện tại
    attempts: int = 0
    correct: int = 0
    history: List[bool] = field(default_factory=list)
    last_reviewed_at: Optional[datetime] = None


class BKTModel:
    """Mô hình BKT theo dõi kiến thức Bayes cho một kỹ năng.

    Mô hình này theo dõi xác suất sinh viên đã thành thạo một kỹ năng,
    ký hiệu là P(L). Mỗi lần sinh viên trả lời đúng hoặc sai, mô hình thực
    hiện hai bước:
    1. Cập nhật hậu nghiệm bằng định lý Bayes dựa trên quan sát vừa nhận.
    2. Áp dụng xác suất học P(T) để ước lượng trạng thái ở lượt tiếp theo.

    BKT giả định từng kỹ năng được theo dõi độc lập. Vì vậy một đối tượng
    `BKTModel` thường đi kèm một bộ `BKTParams` cho đúng kỹ năng hoặc chủ đề.

    Công thức chính:
        P(L_t | correct) = P(L_t) * (1 - P(S)) / P(correct)
        P(L_t | wrong)   = P(L_t) * P(S) / P(wrong)
        P(L_{t+1})       = P(L_t | obs) + (1 - P(L_t | obs)) * P(T)
    """

    def __init__(self, params: BKTParams | None = None):
        self.params = params or BKTParams()

    def update(
        self,
        state: SkillState,
        is_correct: bool,
        review_date: Optional[datetime] = None,
    ) -> SkillState:
        """Cập nhật xác suất thành thạo sau một lần quan sát.

        Một quan sát ở đây là kết quả đúng/sai của sinh viên cho một câu hỏi
        thuộc kỹ năng đang xét. Nếu câu trả lời đúng, xác suất thành thạo
        thường tăng, nhưng mức tăng phụ thuộc vào `p_guess` vì sinh viên vẫn
        có thể đoán đúng. Nếu câu trả lời sai, xác suất thành thạo thường
        giảm, nhưng không nhất thiết về 0 vì vẫn có khả năng `p_slip`.

        Tham số:
            state: Trạng thái kỹ năng hiện tại, bao gồm P(L_t), số lượt làm
                và lịch sử trả lời.
            is_correct: `True` nếu sinh viên trả lời đúng, `False` nếu sai.
            review_date: Thời điểm quan sát này xảy ra, dùng để cập nhật
                `last_reviewed_at`. Nếu không truyền vào, dùng thời điểm
                hiện tại.

        Trả về:
            Chính đối tượng `SkillState` đã được cập nhật với P(L_{t+1}),
            tăng số lượt làm, tăng số câu đúng nếu phù hợp, ghi thêm lịch
            sử quan sát và cập nhật `last_reviewed_at`.
        """
        p_l = state.p_mastery
        p_g = self.params.p_guess
        p_s = self.params.p_slip
        p_t = self.params.p_learn

        # ── Bước 1: cập nhật hậu nghiệm theo định lý Bayes ──
        if is_correct:
            # P(correct) = P(L)*P(¬S) + P(¬L)*P(G)
            p_correct = p_l * (1 - p_s) + (1 - p_l) * p_g
            # P(L | correct) = P(L)*P(¬S) / P(correct)
            p_l_given_obs = (p_l * (1 - p_s)) / max(p_correct, 1e-10)
        else:
            # P(wrong) = P(L)*P(S) + P(¬L)*P(¬G)
            p_wrong = p_l * p_s + (1 - p_l) * (1 - p_g)
            # P(L | wrong) = P(L)*P(S) / P(wrong)
            p_l_given_obs = (p_l * p_s) / max(p_wrong, 1e-10)

        # ── Bước 2: chuyển trạng thái học được ──
        # P(L_{t+1}) = P(L|obs) + P(¬L|obs) * P(T)
        p_l_new = p_l_given_obs + (1 - p_l_given_obs) * p_t

        # Ép về khoảng [0, 1]
        p_l_new = max(0.0, min(1.0, p_l_new))

        # Cập nhật trạng thái
        state.p_mastery = p_l_new
        state.attempts += 1
        state.correct += int(is_correct)
        state.history.append(is_correct)
        state.last_reviewed_at = review_date or datetime.utcnow()

        return state

    def update_sequence(self, state: SkillState, responses: List[bool]) -> SkillState:
        """Cập nhật xác suất thành thạo theo một chuỗi câu trả lời.

        Hàm này lần lượt đưa từng kết quả đúng/sai vào `update`, nhờ đó mô
        phỏng quá trình sinh viên làm nhiều câu hỏi liên tiếp cho cùng một
        kỹ năng. Thứ tự trong `responses` rất quan trọng vì BKT cập nhật xác
        suất sau từng bước và dùng trạng thái mới cho bước kế tiếp.

        Tham số:
            state: Trạng thái kỹ năng ban đầu trước khi xử lý chuỗi.
            responses: Danh sách boolean, trong đó `True` nghĩa là đúng và
                `False` nghĩa là sai.

        Trả về:
            Trạng thái kỹ năng sau khi đã xử lý toàn bộ chuỗi câu trả lời.
        """
        for is_correct in responses:
            state = self.update(state, is_correct)
        return state

    def predict_correct(self, state: SkillState) -> float:
        """Dự đoán xác suất sinh viên trả lời đúng ở lượt tiếp theo.

        Dự đoán này kết hợp hai khả năng: sinh viên đã thành thạo và không
        trả lời sai ngoài ý muốn, hoặc sinh viên chưa thành thạo nhưng đoán
        đúng. Giá trị trả về thường được dùng để chọn câu hỏi phù hợp, ước
        lượng độ sẵn sàng của sinh viên, hoặc hiển thị mức tự tin của hệ
        thống.

        P(correct_next) = P(L) * (1 - P(S)) + (1 - P(L)) * P(G)
        """
        p_l = state.p_mastery
        p_g = self.params.p_guess
        p_s = self.params.p_slip
        return p_l * (1 - p_s) + (1 - p_l) * p_g

    def is_mastered(self, state: SkillState, threshold: float = 0.95) -> bool:
        """Kiểm tra một kỹ năng đã được xem là thành thạo hay chưa.

        Hệ thống coi kỹ năng là thành thạo khi xác suất P(L) hiện tại lớn
        hơn hoặc bằng ngưỡng `threshold`. Ngưỡng mặc định 0.95 khá chặt,
        phù hợp khi chỉ muốn đánh dấu thành thạo sau khi mô hình rất tự tin.

        Tham số:
            state: Trạng thái kỹ năng hiện tại cần kiểm tra.
            threshold: Ngưỡng xác suất để công nhận thành thạo.

        Trả về:
            `True` nếu P(L) >= `threshold`, ngược lại trả về `False`.
        """
        return state.p_mastery >= threshold

    def mastery_level(self, state: SkillState) -> str:
        """Chuyển xác suất thành thạo thành nhãn dễ đọc cho giao diện.

        Các mức được chia theo khoảng xác suất:
        từ 0.95 trở lên là "Thành thạo", từ 0.70 là "Tốt", từ 0.40 là
        "Trung bình", và thấp hơn là "Yếu". Hàm này chỉ phục vụ diễn giải
        cho người dùng, không làm thay đổi trạng thái BKT.
        """
        p = state.p_mastery
        if p >= 0.95:
            return "Thành thạo"
        elif p >= 0.7:
            return "Tốt"
        elif p >= 0.4:
            return "Trung bình"
        else:
            return "Yếu"

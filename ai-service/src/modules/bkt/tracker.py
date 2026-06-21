"""Bộ theo dõi BKT cho nhiều kỹ năng của một sinh viên.

Module này quản lý nhiều trạng thái BKT cùng lúc, mỗi trạng thái tương ứng
với một kỹ năng hoặc chủ đề. Thiết kế được điều khiển bằng dữ liệu: tham số
BKT được nạp từ file `bkt_topics.json`, nên khi thêm môn học hoặc chủ đề mới
chỉ cần cập nhật JSON thay vì sửa logic Python.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from src.modules.bkt.model import BKTModel, BKTParams, SkillState


# ═══════════════════════════════════════════════════════════════════════════
# Bộ nạp cấu hình — đọc bkt_topics.json và tạo bảng tham số
# ═══════════════════════════════════════════════════════════════════════════

_CONFIG_PATH = Path(__file__).parent / "bkt_topics.json"

# Bảng đăng ký toàn cục: topic_id → BKTParams
_TOPIC_PARAMS: Dict[str, BKTParams] = {}

# Metadata môn học: topic_id → thông tin môn học
_TOPIC_SUBJECTS: Dict[str, str] = {}

# Tham số mặc định dùng khi không tìm thấy topic
_DEFAULT_PARAMS = BKTParams()

# Tên nhóm khi topic chưa có metadata môn học.
_UNKNOWN_SUBJECT = "Chưa phân loại"

# Các chiến lược học tương ứng với từng khoảng P(L).
REVIEW_FOUNDATION = "review_foundation"
REINFORCE = "reinforce"
ADVANCE = "advance"
CHALLENGE = "challenge"

LEARNING_ACTIONS = (
    REVIEW_FOUNDATION,
    REINFORCE,
    ADVANCE,
    CHALLENGE,
)


def _resolve_topic_params(topic_cfg: dict, presets: dict) -> BKTParams:
    """Chuyển cấu hình một chủ đề trong JSON thành `BKTParams`.

    Nếu chủ đề khai báo `preset`, hàm lấy bộ tham số nền từ `presets`. Sau đó
    các khóa cụ thể như `p_init`, `p_learn`, `p_guess`, `p_slip` sẽ ghi đè
    lên bộ tham số nền. Cách này giúp cấu hình ngắn gọn cho phần lớn chủ đề
    nhưng vẫn cho phép tinh chỉnh riêng từng kỹ năng khi có dữ liệu tốt hơn.

    Tham số:
        topic_cfg: Cấu hình JSON của một chủ đề.
        presets: Các bộ tham số mẫu được khai báo trong file cấu hình.

    Trả về:
        Một đối tượng `BKTParams` đã hợp nhất bộ tham số nền và phần ghi đè
        của chủ đề.
    """
    if "preset" in topic_cfg:
        preset_name = topic_cfg["preset"]
        base = dict(presets.get(preset_name, presets.get("medium", {})))
    else:
        base = {}

    # Áp dụng ghi đè riêng của chủ đề (mọi khóa trừ "preset")
    for key in ("p_init", "p_learn", "p_guess", "p_slip"):
        if key in topic_cfg:
            base[key] = topic_cfg[key]

    return BKTParams(**base) if base else BKTParams()


def load_config(config_path: Optional[Path] = None) -> None:
    """Nạp tham số chủ đề từ file JSON vào bảng đăng ký toàn cục.

    Hàm đọc cấu hình mặc định, danh sách môn học và danh sách chủ đề từ JSON,
    sau đó cập nhật `_TOPIC_PARAMS` và `_TOPIC_SUBJECTS`. Có thể gọi nhiều
    lần để nạp lại cấu hình sau khi chỉnh `bkt_topics.json`, ví dụ trong quá
    trình phát triển hoặc khi muốn thay đổi tham số mà không khởi động lại
    toàn bộ ứng dụng.

    Tham số:
        config_path: Đường dẫn tới file JSON cấu hình. Nếu không truyền vào,
            hàm dùng `bkt_topics.json` nằm cùng thư mục với module này.

    Trả về:
        Không trả về giá trị. Tác dụng chính là cập nhật bảng đăng ký trong
        module.
    """
    global _DEFAULT_PARAMS

    path = config_path or _CONFIG_PATH
    if not path.exists():
        return

    with open(path, "r", encoding="utf-8") as f:
        config = json.load(f)

    presets = config.get("presets", {})

    # Nạp tham số mặc định
    if "default" in config:
        _DEFAULT_PARAMS = BKTParams(**config["default"])

    # Nạp toàn bộ môn học → chủ đề
    for subject_key, subject_data in config.get("subjects", {}).items():
        subject_name = subject_data.get("name", subject_key)

        for topic_id, topic_cfg in subject_data.get("topics", {}).items():
            _TOPIC_PARAMS[topic_id] = _resolve_topic_params(topic_cfg, presets)
            _TOPIC_SUBJECTS[topic_id] = subject_name


def get_topic_params(topic_id: str) -> BKTParams:
    """Lấy bộ tham số BKT cho một chủ đề.

    Nếu `topic_id` đã được đăng ký trong bảng toàn cục, hàm trả về tham số
    riêng của chủ đề đó. Nếu chưa có, hàm dùng `_DEFAULT_PARAMS` để hệ thống
    vẫn có thể theo dõi kỹ năng mới mà không bị lỗi.
    """
    return _TOPIC_PARAMS.get(topic_id, _DEFAULT_PARAMS)


def get_topic_subject(topic_id: str) -> Optional[str]:
    """Lấy tên môn học chứa chủ đề.

    Trả về tên môn học đã được nạp từ JSON nếu chủ đề tồn tại trong bảng đăng
    ký. Nếu chủ đề chưa được đăng ký hoặc không có metadata môn học, hàm trả về
    `None`.
    """
    return _TOPIC_SUBJECTS.get(topic_id)


# Tự động nạp cấu hình khi module được import
load_config()


def _subject_for_skill(skill_id: str) -> str:
    """Trả về tên môn học của skill, hoặc nhóm mặc định nếu chưa biết."""
    return get_topic_subject(skill_id) or _UNKNOWN_SUBJECT


def _subject_matches(skill_id: str, subject: Optional[str]) -> bool:
    """Kiểm tra skill có thuộc môn đang lọc không.

    Nếu `subject` là `None`, mọi skill đều được nhận. So sánh không phân biệt
    hoa thường để caller có thể truyền tên môn từ API hoặc database dễ hơn.
    """
    if subject is None:
        return True
    return _subject_for_skill(skill_id).casefold() == subject.strip().casefold()


def learning_action_for_mastery(p_mastery: float) -> str:
    """Chọn chiến lược học tiếp theo dựa trên xác suất thành thạo.

    Các khoảng đang dùng:
    - dưới 0.40: ôn lại nền tảng
    - từ 0.40 đến dưới 0.70: củng cố
    - từ 0.70 đến dưới 0.95: học nâng cao
    - từ 0.95 trở lên: thử thách hoặc có thể bỏ qua ôn tập thường
    """
    if p_mastery < 0.4:
        return REVIEW_FOUNDATION
    if p_mastery < 0.7:
        return REINFORCE
    if p_mastery < 0.95:
        return ADVANCE
    return CHALLENGE


# ═══════════════════════════════════════════════════════════════════════════
# Bộ theo dõi sinh viên
# ═══════════════════════════════════════════════════════════════════════════


class StudentTracker:
    """Theo dõi trạng thái kiến thức của một sinh viên trên nhiều kỹ năng.

    Mỗi `StudentTracker` gắn với một `student_id` và lưu các `SkillState`
    riêng cho từng `skill_id`. Khi gặp kỹ năng mới, bộ theo dõi tự tạo trạng
    thái ban đầu, lấy tham số BKT tương ứng từ bảng đăng ký đã nạp từ
    `bkt_topics.json`, rồi tạo `BKTModel` để cập nhật kỹ năng đó.

    Lớp này là lớp điều phối ở tầng ứng dụng: bên ngoài chỉ cần gọi
    `record_response` với kết quả đúng/sai, còn việc chọn tham số, cập nhật
    xác suất, tổng hợp mức thành thạo và tìm kỹ năng yếu được xử lý bên trong.
    """

    def __init__(self, student_id: str):
        self.student_id = student_id
        self._skills: Dict[str, SkillState] = {}
        self._models: Dict[str, BKTModel] = {}

    def get_skill(self, skill_id: str) -> SkillState:
        """Lấy trạng thái của một kỹ năng, hoặc tạo mới nếu chưa tồn tại.

        Khi `skill_id` xuất hiện lần đầu, tracker tạo `SkillState` mặc định
        và khởi tạo `BKTModel` bằng tham số lấy từ bảng đăng ký toàn cục. Nếu
        chủ đề chưa được đăng ký trong JSON, hàm vẫn dùng tham số mặc định để
        luồng ghi nhận câu trả lời không bị gián đoạn.

        Tham số:
            skill_id: Định danh kỹ năng hoặc chủ đề cần truy xuất.

        Trả về:
            Trạng thái `SkillState` đang được tracker quản lý cho kỹ năng đó.
        """
        if skill_id not in self._skills:
            self._skills[skill_id] = SkillState(skill_id=skill_id)
            params = get_topic_params(skill_id)
            self._models[skill_id] = BKTModel(params)
        return self._skills[skill_id]

    def record_response(
        self,
        skill_id: str,
        is_correct: bool,
        review_date: Optional[datetime] = None,
    ) -> SkillState:
        """Ghi nhận một câu trả lời của sinh viên và cập nhật mức thành thạo.

        Đây là phương thức chính mà các phần khác của hệ thống nên gọi sau
        khi sinh viên làm xong một câu hỏi. Bộ theo dõi sẽ lấy đúng mô hình
        của `skill_id`, cập nhật xác suất thành thạo theo BKT và trả về
        trạng thái mới nhất.

        Tham số:
            skill_id: Kỹ năng hoặc chủ đề mà câu trả lời thuộc về.
            is_correct: `True` nếu câu trả lời đúng, `False` nếu sai.
            review_date: Thời điểm câu trả lời này xảy ra (ghi vào
                `last_reviewed_at` của skill). Nếu không truyền vào, dùng
                thời điểm hiện tại.

        Trả về:
            `SkillState` đã được cập nhật sau quan sát này.
        """
        state = self.get_skill(skill_id)
        model = self._models[skill_id]
        return model.update(state, is_correct, review_date)

    def get_all_mastery(self) -> Dict[str, dict]:
        """Tổng hợp mức thành thạo của toàn bộ kỹ năng đang được theo dõi.

        Mỗi phần tử kết quả chứa xác suất thành thạo đã làm tròn, nhãn mức
        độ, trạng thái đã thành thạo hay chưa, số lượt làm, độ chính xác thực
        tế, xác suất dự đoán đúng ở lượt tiếp theo và tên môn học nếu có.
        Hàm này phù hợp để trả dữ liệu cho bảng điều khiển hoặc API hồ sơ học
        tập.
        """
        result = {}
        for skill_id, state in self._skills.items():
            model = self._models[skill_id]
            result[skill_id] = {
                "p_mastery": round(state.p_mastery, 4),
                "level": model.mastery_level(state),
                "is_mastered": model.is_mastered(state),
                "attempts": state.attempts,
                "accuracy": round(state.correct / max(state.attempts, 1), 3),
                "predict_correct": round(model.predict_correct(state), 4),
                "subject": get_topic_subject(skill_id),
                "learning_action": learning_action_for_mastery(state.p_mastery),
            }
        return result

    def get_weak_skills(self, threshold: float = 0.4) -> list[str]:
        """Lấy danh sách kỹ năng cần ôn nền tảng.

        Hàm này được giữ để tương thích với router hiện tại. Với luồng mới,
        nên dùng `get_learning_plan` để nhận cả kỹ năng yếu, trung bình, tốt
        và thành thạo theo từng môn học.
        """
        return [
            skill_id
            for skill_id, state in self._skills.items()
            if state.p_mastery < threshold
        ]

    def get_learning_plan(
        self,
        subject: Optional[str] = None,
        include_challenge: bool = True,
    ) -> Dict[str, Dict[str, Dict[str, SkillState]]]:
        """Nhóm kỹ năng theo môn học và chiến lược học tiếp theo.

        Kết quả có dạng:
        `{môn học: {chiến lược học: {skill_id: SkillState}}}`.

        Đây là output phù hợp cho module sinh content: cùng một môn học có thể
        có skill cần ôn lại nền tảng, skill cần củng cố, skill nên học nâng cao
        và skill đã đủ tốt để đưa vào bài thử thách. Nếu `subject` được truyền
        vào, hàm chỉ trả các skill thuộc môn đó.

        Tham số:
            subject: Tên môn học cần lọc. Nếu bỏ trống, trả toàn bộ môn học.
            include_challenge: Có đưa nhóm `challenge` vào kết quả hay không.

        Trả về:
            Dict lồng nhau, trong đó leaf value là chính `SkillState` để các
            module nội bộ có thể dùng đầy đủ `p_mastery`, `attempts`, `correct`
            và `history`.
        """
        plan: Dict[str, Dict[str, Dict[str, SkillState]]] = {}

        for skill_id, state in self._skills.items():
            if not _subject_matches(skill_id, subject):
                continue

            action = learning_action_for_mastery(state.p_mastery)
            if action == CHALLENGE and not include_challenge:
                continue

            subject_name = _subject_for_skill(skill_id)
            subject_plan = plan.setdefault(
                subject_name,
                {action_name: {} for action_name in LEARNING_ACTIONS},
            )
            subject_plan[action][skill_id] = state

        return plan

    def get_learning_plan_summary(
        self,
        subject: Optional[str] = None,
        include_challenge: bool = True,
    ) -> Dict[str, Dict[str, list[str]]]:
        """Trả learning plan bản gọn chỉ gồm danh sách `skill_id`.

        Dùng hàm này khi caller không cần toàn bộ `SkillState`, ví dụ chuẩn bị
        payload ngắn cho API hoặc log.
        """
        plan = self.get_learning_plan(subject, include_challenge)
        return {
            subject_name: {
                action: list(skills.keys())
                for action, skills in action_groups.items()
            }
            for subject_name, action_groups in plan.items()
        }

    def get_priority_review(self, n: int = 5) -> list[dict]:
        """Lấy top-N kỹ năng cần ưu tiên ôn tập nhất.

        Hàm bỏ qua các kỹ năng đã đạt ngưỡng thành thạo, sau đó sắp xếp các
        kỹ năng còn lại theo P(L) tăng dần để đưa kỹ năng yếu nhất lên trước.
        Mỗi mục trả về gồm `skill_id`, xác suất thành thạo, nhãn mức độ, số
        lượt đã làm và môn học nếu có. Đây là dữ liệu phù hợp cho tính năng
        gợi ý "nên ôn gì tiếp theo".

        Tham số:
            n: Số kỹ năng tối đa cần trả về.

        Trả về:
            Danh sách tối đa `n` dict, đã sắp xếp từ cần ôn nhất đến ít cần
            hơn.
        """
        skills = [
            {
                "skill_id": sid,
                "p_mastery": round(state.p_mastery, 4),
                "level": self._models[sid].mastery_level(state),
                "attempts": state.attempts,
                "subject": get_topic_subject(sid),
            }
            for sid, state in self._skills.items()
            if not self._models[sid].is_mastered(state)
        ]
        skills.sort(key=lambda x: x["p_mastery"])
        return skills[:n]

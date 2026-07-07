"""Schema validation cho output JSON của flashcard & quiz (DETERMINISTIC).

Luồng create_study_package KHÔNG stream -> có thể gate cứng ở đây. Model đôi khi
trả JSON thiếu field, thiếu/thừa option, correct_index ngoài range... nếu build
thẳng như cũ (item["front"], item["correct_index"]) sẽ KeyError/IndexError làm
vỡ cả gói học tập hoặc gửi card hỏng xuống FE.

Chiến lược: LỌC BỎ item hỏng + log, giữ lại item hợp lệ. Nếu không còn item nào
hợp lệ -> raise ValueError (giữ nguyên hành vi cũ khi JSON hỏng hoàn toàn).
"""

from __future__ import annotations

from src.modules.content.core.logger import get_logger
from src.modules.content.models.schemas import Flashcard, Question

logger = get_logger(__name__)

# Số lựa chọn bắt buộc cho mỗi câu trắc nghiệm (theo build_quiz_prompt).
_REQUIRED_OPTIONS = 4


def _is_nonempty_str(value: object) -> bool:
    """True nếu value là chuỗi không rỗng (sau strip)."""
    return isinstance(value, str) and bool(value.strip())


def validate_flashcards(
    raw_items: object, default_tag: str
) -> list[Flashcard]:
    """Validate + parse JSON flashcard thành list Flashcard, bỏ item hỏng.

    Args:
        raw_items: Dữ liệu đã json.loads (kỳ vọng là list các dict).
        default_tag: Tag mặc định khi item thiếu tag.

    Returns:
        Danh sách Flashcard hợp lệ.

    Raises:
        ValueError: Nếu dữ liệu không phải list, hoặc không còn card hợp lệ nào.
    """
    if not isinstance(raw_items, list):
        raise ValueError(
            f"Flashcard JSON phải là list, nhận được {type(raw_items).__name__}"
        )

    valid: list[Flashcard] = []
    for i, item in enumerate(raw_items):
        # Từng card phải là dict có front/back là chuỗi không rỗng.
        if not isinstance(item, dict):
            logger.warning("flashcard[%d] bỏ qua | không phải dict", i)
            continue
        if not _is_nonempty_str(item.get("front")):
            logger.warning("flashcard[%d] bỏ qua | thiếu/rỗng 'front'", i)
            continue
        if not _is_nonempty_str(item.get("back")):
            logger.warning("flashcard[%d] bỏ qua | thiếu/rỗng 'back'", i)
            continue

        tag = item.get("tag")
        valid.append(
            Flashcard(
                front=item["front"].strip(),
                back=item["back"].strip(),
                tag=tag.strip() if _is_nonempty_str(tag) else default_tag,
            )
        )

    if not valid:
        raise ValueError("Không có flashcard hợp lệ nào sau khi validate")

    if len(valid) < len(raw_items):
        logger.warning(
            "flashcard validation | giữ %d/%d card hợp lệ",
            len(valid), len(raw_items),
        )

    return valid


def validate_quiz_questions(raw_items: object, topic: str) -> list[Question]:
    """Validate + parse JSON quiz thành list Question, bỏ câu hỏi hỏng.

    Kiểm tra mỗi câu: có 'text'; 'options' đúng {n} lựa chọn không rỗng;
    'correct_index' là int trong [0, {n}).

    Args:
        raw_items: Dữ liệu đã json.loads (kỳ vọng là list các dict).
        topic: Topic mặc định khi item thiếu topic.

    Returns:
        Danh sách Question hợp lệ.

    Raises:
        ValueError: Nếu dữ liệu không phải list, hoặc không còn câu hỏi hợp lệ.
    """
    if not isinstance(raw_items, list):
        raise ValueError(
            f"Quiz JSON phải là list, nhận được {type(raw_items).__name__}"
        )

    valid: list[Question] = []
    for i, item in enumerate(raw_items):
        if not isinstance(item, dict):
            logger.warning("quiz[%d] bỏ qua | không phải dict", i)
            continue
        if not _is_nonempty_str(item.get("text")):
            logger.warning("quiz[%d] bỏ qua | thiếu/rỗng 'text'", i)
            continue

        options = item.get("options")
        if not isinstance(options, list) or len(options) != _REQUIRED_OPTIONS:
            logger.warning(
                "quiz[%d] bỏ qua | 'options' phải có đúng %d lựa chọn",
                i, _REQUIRED_OPTIONS,
            )
            continue
        if not all(_is_nonempty_str(opt) for opt in options):
            logger.warning("quiz[%d] bỏ qua | có lựa chọn rỗng", i)
            continue

        # bool là subclass của int -> loại riêng để tránh True/False lọt qua.
        ci = item.get("correct_index")
        if isinstance(ci, bool) or not isinstance(ci, int):
            logger.warning("quiz[%d] bỏ qua | 'correct_index' không phải int", i)
            continue
        if not (0 <= ci < len(options)):
            logger.warning(
                "quiz[%d] bỏ qua | 'correct_index'=%s ngoài phạm vi [0,%d)",
                i, ci, len(options),
            )
            continue

        topic_value = item.get("topic")
        valid.append(
            Question(
                text=item["text"].strip(),
                options=[opt.strip() for opt in options],
                correct_index=ci,
                topic=topic_value if _is_nonempty_str(topic_value) else topic,
                bloom_level=item.get("bloom_level") or "hiểu",
                explanation=item.get("explanation") or "",
            )
        )

    if not valid:
        raise ValueError("Không có câu hỏi quiz hợp lệ nào sau khi validate")

    if len(valid) < len(raw_items):
        logger.warning(
            "quiz validation | giữ %d/%d câu hỏi hợp lệ",
            len(valid), len(raw_items),
        )

    return valid

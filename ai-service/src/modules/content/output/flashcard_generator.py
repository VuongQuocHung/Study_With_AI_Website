from __future__ import annotations

import json

from src.modules.content.core.logger import get_logger
from src.modules.content.generation.openai_client import OpenAIClient
from src.modules.content.generation.prompt_builder import build_flashcard_prompt
from src.modules.content.guardrails import validate_flashcards
from src.modules.content.models.schemas import Flashcard

logger = get_logger(__name__)


def generate_flashcards(
    study_notes: str, topic: str, n_cards: int = 10
) -> list[Flashcard]:
    """Sinh flashcard từ nội dung ôn tập để hỗ trợ active recall.

    Yêu cầu OpenAI trả về JSON, sau đó parse thành list Flashcard.
    Mỗi Flashcard có:
    - front: câu hỏi hoặc thuật ngữ
    - back: câu trả lời hoặc định nghĩa
    - tag: topic liên quan

    Flashcard được thiết kế theo nguyên tắc "minimum information principle":
    mỗi card chỉ kiểm tra một khái niệm duy nhất.

    Args:
        study_notes: Chuỗi Markdown từ generate_study_notes(),
                     dùng làm nguồn nội dung để sinh flashcard.
        topic: Chủ đề chính để gắn tag cho tất cả flashcard.
        n_cards: Số lượng flashcard cần sinh. Mặc định 10.

    Returns:
        Danh sách Flashcard đã được parse từ JSON response của OpenAI.

    Raises:
        ValueError: Nếu OpenAI trả về JSON không đúng format.
    """
    prompt = build_flashcard_prompt(study_notes, topic, n_cards)
    raw = OpenAIClient().generate(prompt, temperature=0.5)

    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1])

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Invalid JSON from flashcard generation | raw=%s", raw[:200])
        raise ValueError(
            f"OpenAI trả về JSON không hợp lệ cho flashcard: {exc}"
        ) from exc

    # Schema validation (deterministic): lọc bỏ card thiếu/rỗng field thay vì
    # để KeyError làm vỡ. Raise nếu không còn card hợp lệ nào.
    return validate_flashcards(data, default_tag=topic)

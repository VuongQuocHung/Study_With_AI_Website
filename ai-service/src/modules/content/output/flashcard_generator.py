from __future__ import annotations

import json
import re

from src.modules.content.core.logger import get_logger
from src.modules.content.generation.openai_client import OpenAIClient
from src.modules.content.generation.prompt_builder import build_flashcard_prompt
from src.modules.content.guardrails import validate_flashcards
from src.modules.content.models.schemas import Flashcard

logger = get_logger(__name__)

_MAX_FLASHCARD_PARSE_ATTEMPTS = 2
_INVALID_JSON_BACKSLASH = re.compile(r'\\(?!["\\/bfnrt]|u[0-9a-fA-F]{4})')


def _extract_json_payload(raw: str) -> str:
    """Lấy JSON array từ response, bỏ code fence hoặc text thừa nếu có."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    start = cleaned.find("[")
    end = cleaned.rfind("]")
    if start != -1 and end != -1 and start < end:
        return cleaned[start : end + 1]
    return cleaned


def _repair_invalid_backslashes(payload: str) -> str:
    """Escape các backslash không hợp lệ trong JSON string.

    LLM hay trả các chuỗi như "\\max" hoặc "\\(" trong flashcard. Với JSON,
    những escape này không hợp lệ, nên cần đổi thành "\\\\max" / "\\\\(" trước
    khi gọi json.loads.
    """
    return _INVALID_JSON_BACKSLASH.sub(r"\\\\", payload)


def _load_flashcard_json(raw: str) -> object:
    """Parse JSON flashcard, thử repair lỗi escape phổ biến trước khi fail."""
    payload = _extract_json_payload(raw)
    try:
        return json.loads(payload)
    except json.JSONDecodeError as first_exc:
        repaired = _repair_invalid_backslashes(payload)
        if repaired != payload:
            try:
                return json.loads(repaired)
            except json.JSONDecodeError:
                pass
        raise first_exc


def _build_retry_prompt(original_prompt: str, raw: str, error: Exception) -> str:
    excerpt = raw.strip()[:1200]
    return f"""\
{original_prompt}

## Sửa lỗi định dạng JSON
Lần trả lời trước KHÔNG parse được bằng json.loads vì lỗi:
{error}

Hãy tạo lại đúng JSON array hợp lệ. Bắt buộc:
- Chỉ trả về JSON array, không markdown, không code fence.
- Không dùng LaTeX/backslash trong front/back/tag.
- Nếu bắt buộc có ký tự backslash trong chuỗi JSON, phải escape thành "\\\\".
- Không có dấu phẩy thừa ở cuối array/object.

Đoạn response lỗi để tham khảo:
{excerpt}
"""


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
    client = OpenAIClient()
    raw = ""
    last_exc: Exception | None = None

    for attempt in range(1, _MAX_FLASHCARD_PARSE_ATTEMPTS + 1):
        active_prompt = prompt if attempt == 1 else _build_retry_prompt(prompt, raw, last_exc or "")
        raw = client.generate(active_prompt, temperature=0.5 if attempt == 1 else 0.2)

        try:
            data = _load_flashcard_json(raw)
            # Schema validation (deterministic): lọc bỏ card thiếu/rỗng field
            # thay vì để KeyError làm vỡ. Raise nếu không còn card hợp lệ nào.
            return validate_flashcards(data, default_tag=topic)
        except (json.JSONDecodeError, ValueError) as exc:
            last_exc = exc
            if attempt < _MAX_FLASHCARD_PARSE_ATTEMPTS:
                logger.warning(
                    "Flashcard JSON invalid, retrying | attempt=%d/%d | error=%s | raw=%s",
                    attempt,
                    _MAX_FLASHCARD_PARSE_ATTEMPTS,
                    exc,
                    raw[:200],
                )
                continue

    logger.error("Invalid JSON from flashcard generation | raw=%s", raw[:500])
    raise ValueError(
        f"OpenAI trả về JSON không hợp lệ cho flashcard: {last_exc}"
    ) from last_exc

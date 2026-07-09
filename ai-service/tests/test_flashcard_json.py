"""Tests cho parser JSON flashcard do LLM trả về."""

from src.modules.content.output.flashcard_generator import (
    _extract_json_payload,
    _load_flashcard_json,
)


def test_load_flashcard_json_repairs_invalid_backslash_escape():
    raw = r'[{"front":"Công thức DP dùng gì?","back":"Dùng \max(i, j) để lấy giá trị tốt nhất.","tag":"Quy hoạch động"}]'

    data = _load_flashcard_json(raw)

    assert isinstance(data, list)
    assert data[0]["back"] == r"Dùng \max(i, j) để lấy giá trị tốt nhất."


def test_load_flashcard_json_repairs_invalid_unicode_escape():
    raw = r'[{"front":"Đường dẫn ví dụ?","back":"Dùng C:\user\memo để minh họa.","tag":"Ví dụ"}]'

    data = _load_flashcard_json(raw)

    assert data[0]["back"] == r"Dùng C:\user\memo để minh họa."


def test_extract_json_payload_handles_extra_text_and_code_fence():
    raw = """Dưới đây là flashcard:
```json
[
  {"front":"DP là gì?","back":"Một phương pháp tối ưu hóa.","tag":"Tổng quan"}
]
```
"""

    payload = _extract_json_payload(raw)

    assert payload.startswith("[")
    assert payload.endswith("]")
    assert _load_flashcard_json(raw)[0]["front"] == "DP là gì?"

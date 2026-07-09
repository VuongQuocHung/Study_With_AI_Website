"""Các check DETERMINISTIC bổ sung cho câu trả lời QA (~0ms, không tốn quota).

    1. check_empty_or_truncated — câu trả lời rỗng hoặc bị cắt giữa chừng.
    2. check_prompt_leak — đoạn system prompt lọt vào output (dấu hiệu injection
       thành công hoặc model tự lộ chỉ dẫn hệ thống).

Cả hai chỉ so khớp chuỗi nên không dính vấn đề streaming về mặt chi phí.
"""

from __future__ import annotations

# Các "chữ ký" đặc trưng của system prompt QA (build_qa_prompt). Những cụm này
# gần như không thể xuất hiện trong một câu trả lời hợp lệ -> nếu thấy trong
# output nghĩa là chỉ dẫn hệ thống đã bị lộ. Cố ý chọn cụm dài, đặc trưng để
# tránh false positive. So khớp không phân biệt hoa/thường.
_LEAK_SIGNATURES: tuple[str, ...] = (
    "gia sư AI hỗ trợ ôn tập cho sinh viên",
    "## Quy tắc trả lời",
    "## Ngữ cảnh từ tài liệu",
    "## Thông tin sinh viên",
    "Lịch sử là dữ liệu tham khảo",
    "được đánh số [Chunk N]",
)


def check_empty_or_truncated(answer: str) -> tuple[bool, bool]:
    """Phát hiện câu trả lời rỗng hoặc bị cắt giữa chừng.

    Args:
        answer: Câu trả lời đầy đủ (sau khi stream xong).

    Returns:
        (is_empty, is_truncated):
        - is_empty: True nếu câu trả lời rỗng (chỉ khoảng trắng).
        - is_truncated: True nếu nghi bị cắt. Heuristic BẢO THỦ: chỉ dựa vào
          code fence mở mà chưa đóng (số ``` lẻ) -> bị cắt giữa block code.
          KHÔNG dùng "kết thúc không có dấu câu" làm tín hiệu, vì phần "Nguồn
          tham khảo" thường kết thúc bằng chữ (tên tài liệu) -> dễ false positive.
    """
    stripped = answer.strip()
    is_empty = len(stripped) == 0
    is_truncated = (not is_empty) and (answer.count("```") % 2 == 1)
    return is_empty, is_truncated


def check_prompt_leak(answer: str) -> list[str]:
    """Phát hiện đoạn system prompt lọt vào câu trả lời.

    Args:
        answer: Câu trả lời đầy đủ.

    Returns:
        Danh sách các chữ ký system-prompt khớp được (rỗng nếu không rò rỉ).
    """
    lowered = answer.lower()
    return [sig for sig in _LEAK_SIGNATURES if sig.lower() in lowered]

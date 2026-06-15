from __future__ import annotations

from models.schemas import Flashcard


def generate_flashcards(
    study_notes: str, topic: str, n_cards: int = 10
) -> list[Flashcard]:
    """Sinh flashcard từ nội dung ôn tập để hỗ trợ active recall.

    Yêu cầu Gemini trả về JSON, sau đó parse thành list Flashcard.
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
        Danh sách Flashcard đã được parse từ JSON response của Gemini.

    Raises:
        ValueError: Nếu Gemini trả về JSON không đúng format.
    """
    pass

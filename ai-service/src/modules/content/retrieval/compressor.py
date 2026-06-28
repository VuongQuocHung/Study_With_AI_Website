from __future__ import annotations

from src.modules.content.models.schemas import SearchResult


def compress_context(query: str, chunks: list[SearchResult]) -> list[SearchResult]:
    """Loại bỏ các câu không liên quan trong mỗi chunk trước khi đưa vào LLM.

    Tại sao: Một chunk có thể dài 500 token nhưng chỉ 2-3 câu thực sự liên quan
    đến câu hỏi. Nén lại giúp tiết kiệm context window và giảm nhiễu cho LLM.

    Chiến lược: Yêu cầu Gemini trích xuất chỉ những câu trực tiếp trả lời query.
    Chunk hoàn toàn không liên quan sẽ bị loại khỏi danh sách.

    Args:
        query: Câu hỏi của sinh viên.
        chunks: Danh sách chunk đã qua rerank.

    Returns:
        Danh sách chunk với nội dung đã được rút gọn.
        Chunk không liên quan bị loại bỏ hoàn toàn.
        Thứ tự và score được giữ nguyên.
    """
    pass

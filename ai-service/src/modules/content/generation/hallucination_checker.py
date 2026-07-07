from __future__ import annotations

from src.modules.content.core.logger import get_logger
from src.modules.content.generation.openai_client import OpenAIClient
from src.modules.content.models.schemas import SearchResult

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# System prompt cho hallucination check
# ---------------------------------------------------------------------------

_VERIFICATION_PROMPT_TEMPLATE = """\
Bạn là chuyên gia kiểm chứng thông tin (fact-checker) cho hệ thống giáo dục.

## Nhiệm vụ:
Đánh giá xem CÂU TRẢ LỜI bên dưới có được HỖ TRỢ bởi các NGUỒN TÀI LIỆU \
hay không.

## Nguồn tài liệu:
{sources}

## Câu trả lời cần kiểm tra:
{answer}

## Quy tắc đánh giá:
1. Chỉ đánh giá các TUYÊN BỐ VỀ SỰ KIỆN (factual claims) trong câu trả lời.
2. Bỏ qua các phần mang tính giải thích chung, ví dụ minh họa do AI tự viết, \
hoặc câu chuyển tiếp — những phần này KHÔNG tính là hallucination.
3. Nếu câu trả lời nói "Tài liệu không đề cập" hoặc từ chối trả lời vì \
thiếu ngữ cảnh → đó là hành vi đúng, trả về YES.
4. Chỉ trả về NO khi câu trả lời chứa thông tin SAI LỆCH RÕ RÀNG so với \
nguồn tài liệu (VD: nói ngược ý, bịa số liệu, gán nhầm khái niệm).

## Trả lời:
Chỉ trả về DUY NHẤT một từ: YES hoặc NO.
- YES: Câu trả lời được hỗ trợ bởi nguồn (hoặc không có tuyên bố sai).
- NO: Câu trả lời chứa hallucination rõ ràng.
"""


def _format_sources(source_chunks: list[SearchResult]) -> str:
    """Chuyển danh sách chunk thành chuỗi nguồn đánh số.

    Args:
        source_chunks: Các chunk đã dùng làm context.

    Returns:
        Chuỗi sources đã format.
    """
    if not source_chunks:
        return "(Không có nguồn tài liệu.)"

    parts: list[str] = []
    for i, chunk in enumerate(source_chunks, start=1):
        header = f"[{i}]"
        if chunk.section_title:
            header += f" (section: {chunk.section_title})"
        parts.append(f"{header}\n{chunk.content}")

    return "\n\n".join(parts)


def check_hallucination(answer: str, source_chunks: list[SearchResult]) -> bool:
    """Kiểm tra xem câu trả lời có được hỗ trợ bởi các chunk nguồn không.

    Chiến lược: Yêu cầu OpenAI đánh giá: "Dựa chỉ vào các nguồn sau,
    câu trả lời này có chính xác không? Trả lời YES hoặc NO."

    Đây là kiểm tra nhẹ, không phải fact-verification toàn diện.
    Mục tiêu là lọc bỏ các hallucination rõ ràng mà không thêm nhiều độ trễ.

    Args:
        answer: Câu trả lời được sinh ra bởi OpenAI.
        source_chunks: Các chunk đã dùng làm context khi sinh answer.

    Returns:
        True nếu câu trả lời có vẻ được hỗ trợ bởi nguồn,
        False nếu có khả năng hallucination.
    """
    # Nếu không có source chunks → không thể kiểm chứng → mặc định tin tưởng
    if not source_chunks:
        logger.warning("check_hallucination skipped | no source chunks")
        return True

    # Build verification prompt
    sources_text = _format_sources(source_chunks)
    prompt = _VERIFICATION_PROMPT_TEMPLATE.format(
        sources=sources_text,
        answer=answer,
    )

    # Gọi OpenAI với temperature thấp để response nhất quán
    client = OpenAIClient()

    try:
        verdict = client.generate(prompt, temperature=0.1)
    except RuntimeError as exc:
        # Nếu API lỗi → mặc định tin tưởng để không block pipeline
        logger.warning(
            "check_hallucination API failed, defaulting to True | error=%s",
            exc,
        )
        return True

    # Parse verdict: tìm YES hoặc NO trong response
    verdict_upper = verdict.strip().upper()

    # OpenAI có thể trả về "YES." hoặc "YES\n..." → chỉ lấy từ đầu tiên
    first_word = verdict_upper.split()[0].rstrip(".,!") if verdict_upper else ""

    is_supported = first_word == "YES"

    logger.info(
        "check_hallucination | verdict=%s | is_supported=%s | answer_len=%d | n_chunks=%d",
        first_word, is_supported, len(answer), len(source_chunks),
    )

    return is_supported


async def check_hallucination_async(
    answer: str, source_chunks: list[SearchResult]
) -> bool:
    """Bản async của check_hallucination — dùng cho OutputGuard hậu kiểm.

    Giống hệt bản sync về logic nhưng gọi generate_async để có thể chạy đồng
    thời (asyncio.gather) với moderation, tránh block event loop khi stream.

    Args:
        answer: Câu trả lời đã sinh (đầy đủ, sau khi stream xong).
        source_chunks: Các chunk đã dùng làm context.

    Returns:
        True nếu câu trả lời có vẻ được hỗ trợ bởi nguồn (hoặc không kiểm được),
        False nếu có khả năng hallucination.
    """
    # Không có nguồn -> không thể kiểm chứng -> mặc định tin tưởng (fail-open).
    if not source_chunks:
        logger.warning("check_hallucination_async skipped | no source chunks")
        return True

    sources_text = _format_sources(source_chunks)
    prompt = _VERIFICATION_PROMPT_TEMPLATE.format(sources=sources_text, answer=answer)

    client = OpenAIClient()

    try:
        # Verdict chỉ cần 1 từ YES/NO -> giới hạn token nhỏ cho nhanh + rẻ.
        verdict = await client.generate_async(
            prompt, temperature=0.1, max_output_tokens=8
        )
    except RuntimeError as exc:
        # API lỗi -> fail-open để không làm gián đoạn luồng trả lời.
        logger.warning(
            "check_hallucination_async API failed, defaulting to True | error=%s",
            exc,
        )
        return True

    verdict_upper = verdict.strip().upper()
    first_word = verdict_upper.split()[0].rstrip(".,!") if verdict_upper else ""
    is_supported = first_word == "YES"

    logger.info(
        "check_hallucination_async | verdict=%s | is_supported=%s | "
        "answer_len=%d | n_chunks=%d",
        first_word, is_supported, len(answer), len(source_chunks),
    )

    return is_supported

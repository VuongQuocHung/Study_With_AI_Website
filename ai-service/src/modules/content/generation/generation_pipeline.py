from __future__ import annotations

import time
from collections.abc import AsyncGenerator

from src.modules.content.core.logger import get_logger
from src.modules.content.generation.openai_client import OpenAIClient
# from src.modules.content.generation.hallucination_checker import check_hallucination  # tắt tạm để tiết kiệm quota
from src.modules.content.generation.prompt_builder import (
    build_qa_prompt,
    build_study_content_prompt,
)
from src.modules.content.history.models import ChatMessage
from src.modules.content.models.schemas import SearchResult
from src.modules.content.student.profile import StudentProfile

logger = get_logger(__name__)

# Số lần retry tối đa khi phát hiện hallucination
# _MAX_HALLUCINATION_RETRIES = 1  # tắt tạm để tiết kiệm quota

# Suffix thêm vào prompt khi retry để OpenAI trả lời chặt chẽ hơn
# Tắt tạm cùng với hallucination check để tiết kiệm quota — mở lại bằng
# cách bỏ comment toàn bộ block này + phần check trong generate_answer().
# _STRICTER_SUFFIX = """
#
# ⚠️ LƯU Ý QUAN TRỌNG: Lần trả lời trước đã bị phát hiện chứa thông tin \
# không có trong nguồn tài liệu. Lần này hãy:
# 1. CHỈ sử dụng thông tin CÓ TRONG ngữ cảnh ở trên. TUYỆT ĐỐI không suy luận \
# thêm hoặc bịa thông tin.
# 2. Nếu ngữ cảnh không đủ, nói rõ "Tài liệu không đề cập đến vấn đề này" \
# thay vì cố trả lời.
# 3. Trích dẫn nguồn [1], [2]... cho MỌI tuyên bố.
# """


class GenerationPipeline:
    """Điều phối luồng: PromptBuilder → OpenAIClient.

    HallucinationChecker (kiểm tra + retry khi phát hiện bịa thông tin)
    đang TẮT TẠM để tiết kiệm quota — xem comment trong generate_answer().
    """

    def __init__(self) -> None:
        """Khởi tạo GenerationPipeline.

        Tạo OpenAIClient để sinh text.
        """
        self._client = OpenAIClient()
        logger.info("GenerationPipeline initialized")

    # def generate_answer(
    #     self,
    #     query: str,
    #     chunks: list[SearchResult],
    #     profile: StudentProfile,
    # ) -> str:
    #     """Sync answer generation cũ. Dùng generate_answer_stream()."""

        # ── Hallucination check + retry — tắt tạm để tiết kiệm quota ──────
        # # 3. Hallucination check
        # is_supported = check_hallucination(answer, chunks)
        #
        # if is_supported:
        #     return answer
        #
        # # 4. Retry với prompt chặt hơn
        # logger.warning(
        #     "Hallucination detected, retrying with stricter prompt | query=%s",
        #     query[:80],
        # )
        #
        # stricter_prompt = prompt + _STRICTER_SUFFIX
        # answer = self._client.generate(stricter_prompt, temperature=0.3)
        #
        # logger.info(
        #     "generate_answer | retry complete | query=%s | answer_len=%d",
        #     query[:80], len(answer),
        # )
        #
        # # 5. Trả về kết quả retry (không check lại lần nữa để tránh loop)
        # return answer

    async def generate_answer_stream(
        self,
        query: str,
        chunks: list[SearchResult],
        profile: StudentProfile,
        conversation_history: list[ChatMessage] | None = None,
    ) -> AsyncGenerator[str, None]:
        """Sinh câu trả lời dạng stream cho chatbot UI."""
        start = time.perf_counter()
        prompt = build_qa_prompt(
            query,
            chunks,
            profile,
            conversation_history=conversation_history,
        )
        streamed_chars = 0
        ttft_ms: float | None = None

        async for token in self._client.generate_stream(prompt):
            if ttft_ms is None:
                ttft_ms = (time.perf_counter() - start) * 1000.0
            streamed_chars += len(token)
            yield token

        logger.info(
            "generate_answer_stream complete | query=%s | streamed_len=%d "
            "| ttft=%.1fms | latency=%.1fms",
            query[:80], streamed_chars,
            ttft_ms if ttft_ms is not None else -1.0,
            (time.perf_counter() - start) * 1000.0,
        )

    def generate_study_content(
        self,
        topic: str,
        chunks: list[SearchResult],
        profile: StudentProfile,
    ) -> str:
        """Sinh nội dung ôn tập dạng Markdown cho một chủ đề.

        Args:
            topic: Chủ đề cần sinh nội dung.
            chunks: Danh sách chunk liên quan đến topic.
            profile: Profile sinh viên để điều chỉnh độ sâu nội dung.

        Returns:
            Chuỗi Markdown chứa nội dung ôn tập hoàn chỉnh.
        """
        start = time.perf_counter()
        prompt = build_study_content_prompt(topic, chunks, profile)
        content = self._client.generate(prompt, temperature=0.7)

        logger.info(
            "generate_study_content | topic=%s | content_len=%d | latency=%.1fms",
            topic[:60], len(content), (time.perf_counter() - start) * 1000.0,
        )

        return content

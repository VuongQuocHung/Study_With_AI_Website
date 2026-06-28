from __future__ import annotations

from src.modules.content.core.logger import get_logger
from src.modules.content.generation.openai_client import OpenAIClient
# from src.modules.content.generation.hallucination_checker import check_hallucination  # tắt tạm để tiết kiệm quota
from src.modules.content.generation.prompt_builder import (
    build_qa_prompt,
    build_study_content_prompt,
)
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

    def generate_answer(
        self,
        query: str,
        chunks: list[SearchResult],
        profile: StudentProfile,
    ) -> str:
        """Sinh câu trả lời cho câu hỏi của sinh viên.

        Luồng xử lý:
            1. Build QA prompt từ query, chunks, profile
            2. Gọi OpenAI generate
            3. Trả về câu trả lời

        LƯU Ý: Hallucination check (+ retry với prompt chặt hơn) đang bị
        tắt tạm để tiết kiệm quota — xem block code comment bên dưới.
        Muốn mở lại: bỏ comment phần "3. Hallucination check" + "4. Retry"
        và import check_hallucination, _STRICTER_SUFFIX ở đầu file.

        Args:
            query: Câu hỏi gốc của sinh viên.
            chunks: Danh sách chunk đã qua retrieval pipeline.
            profile: Profile sinh viên để cá nhân hóa câu trả lời.

        Returns:
            Chuỗi Markdown chứa câu trả lời kèm trích dẫn nguồn.
        """
        # 1. Build prompt
        prompt = build_qa_prompt(query, chunks, profile)

        # 2. Generate lần đầu
        answer = self._client.generate(prompt, temperature=0.7)

        logger.info(
            "generate_answer | first attempt | query=%s | answer_len=%d",
            query[:80], len(answer),
        )

        return answer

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
        prompt = build_study_content_prompt(topic, chunks, profile)
        content = self._client.generate(prompt, temperature=0.7)

        logger.info(
            "generate_study_content | topic=%s | content_len=%d",
            topic[:60], len(content),
        )

        return content

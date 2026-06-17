from __future__ import annotations

from core.logger import get_logger
from generation.gemini_client import GeminiClient
from generation.hallucination_checker import check_hallucination
from generation.prompt_builder import (
    build_qa_prompt,
    build_study_content_prompt,
)
from models.schemas import SearchResult
from student.profile import StudentProfile

logger = get_logger(__name__)

# Số lần retry tối đa khi phát hiện hallucination
_MAX_HALLUCINATION_RETRIES = 1

# Suffix thêm vào prompt khi retry để Gemini trả lời chặt chẽ hơn
_STRICTER_SUFFIX = """

⚠️ LƯU Ý QUAN TRỌNG: Lần trả lời trước đã bị phát hiện chứa thông tin \
không có trong nguồn tài liệu. Lần này hãy:
1. CHỈ sử dụng thông tin CÓ TRONG ngữ cảnh ở trên. TUYỆT ĐỐI không suy luận \
thêm hoặc bịa thông tin.
2. Nếu ngữ cảnh không đủ, nói rõ "Tài liệu không đề cập đến vấn đề này" \
thay vì cố trả lời.
3. Trích dẫn nguồn [1], [2]... cho MỌI tuyên bố.
"""


class GenerationPipeline:
    """Điều phối luồng: PromptBuilder → GeminiClient → HallucinationChecker.

    Nếu phát hiện hallucination, thử sinh lại một lần với prompt chặt chẽ hơn
    (yêu cầu Gemini chỉ dùng thông tin từ context, không bịa).
    """

    def __init__(self) -> None:
        """Khởi tạo GenerationPipeline.

        Tạo GeminiClient để sinh text.
        """
        self._client = GeminiClient()
        logger.info("GenerationPipeline initialized")

    def generate_answer(
        self,
        query: str,
        chunks: list[SearchResult],
        profile: StudentProfile,
    ) -> str:
        """Sinh câu trả lời đã qua kiểm tra hallucination cho câu hỏi của sinh viên.

        Luồng xử lý:
            1. Build QA prompt từ query, chunks, profile
            2. Gọi Gemini generate
            3. Chạy hallucination check
            4. Nếu hallucination → sinh lại với prompt chặt hơn (tối đa 1 lần retry)
            5. Trả về câu trả lời cuối cùng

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

        # 3. Hallucination check
        is_supported = check_hallucination(answer, chunks)

        if is_supported:
            return answer

        # 4. Retry với prompt chặt hơn
        logger.warning(
            "Hallucination detected, retrying with stricter prompt | query=%s",
            query[:80],
        )

        stricter_prompt = prompt + _STRICTER_SUFFIX
        answer = self._client.generate(stricter_prompt, temperature=0.3)

        logger.info(
            "generate_answer | retry complete | query=%s | answer_len=%d",
            query[:80], len(answer),
        )

        # 5. Trả về kết quả retry (không check lại lần nữa để tránh loop)
        return answer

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

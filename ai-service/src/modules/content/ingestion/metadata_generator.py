"""LLM Metadata Generator — dùng OpenAI để tự động sinh metadata cho chunk.

Gửi nội dung chunk lên OpenAI kèm system prompt yêu cầu phân loại:
    - Tên môn học (tiếng Việt)
    - Danh sách chủ đề cụ thể
    - Mức độ khó
    - Cấp độ Bloom
    - Có chứa code hay không

Kết quả trả về dạng JSON, parse thành ChunkMetadata (Pydantic model).
"""

from __future__ import annotations

import json
import logging
import time

from openai import OpenAI

from src.modules.content.core.config import get_settings
from src.modules.content.models.schemas import Chunk, ChunkMetadata

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt — hướng dẫn OpenAI phân loại chunk
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
Bạn là chuyên gia phân loại nội dung giáo dục đại học Việt Nam.

Nhiệm vụ: Đọc đoạn trích (chunk) từ tài liệu học thuật, rồi trả về metadata \
dưới dạng JSON THUẦN TÚY (không có markdown, không có ```json```, chỉ JSON).

## Quy tắc phân loại:

### 1. subject (bắt buộc, chuỗi, tiếng Việt)
Tên đầy đủ của môn học mà chunk thuộc về.
Dựa vào id_subject được cung cấp để biết được đó là môn nào.
Ví dụ:
- "Cấu trúc dữ liệu và giải thuật"
- "Lập trình hướng đối tượng"
- "Cơ sở dữ liệu"
- "Mạng máy tính"
- "Hệ điều hành"
- "Trí tuệ nhân tạo"
- "Xác suất thống kê"
- "Toán rời rạc"
- ...
Nếu không xác định được môn học cụ thể, ghi "Chưa xác định".

### 2. topics (bắt buộc, mảng chuỗi, tiếng Việt)
Danh sách các chủ đề / khái niệm cụ thể xuất hiện trong chunk.
Dựa vào subject đã biết bên trên để dự đoán chủ đề sát nhất
Mỗi phần tử là một khái niệm ngắn gọn.
Ví dụ: ["Cây nhị phân", "Duyệt cây theo chiều sâu", "Đệ quy"]
Phải có ít nhất 1 chủ đề. Tối đa 8 chủ đề.

### 3. difficulty_level (bắt buộc, chuỗi, tiếng Anh)
Chọn MỘT trong ba giá trị:
- "easy": Khái niệm nền tảng, định nghĩa, ví dụ đơn giản
- "medium": Áp dụng, so sánh, phân tích vấn đề
- "hard": Tối ưu hóa, chứng minh, thiết kế hệ thống phức tạp

### 4. bloom_level (bắt buộc, chuỗi)
Chọn MỘT trong sáu cấp độ Bloom (tiếng Việt):
- "ghi nhớ": Liệt kê, định nghĩa, nhận diện
- "hiểu": Giải thích, mô tả, so sánh
- "áp dụng": Sử dụng kiến thức giải bài tập, viết code
- "phân tích": Phân tích cấu trúc, tìm lỗi, debug
- "đánh giá": So sánh ưu nhược điểm, đề xuất giải pháp
- "sáng tạo": Thiết kế hệ thống mới, kết hợp nhiều khái niệm


## Định dạng đầu ra:
Chỉ trả về JSON object, KHÔNG kèm bất kỳ text giải thích nào.

{
    "subject": "Cấu trúc dữ liệu và giải thuật",
    "topics": ["Cây nhị phân tìm kiếm", "Phép chèn node"],
    "difficulty_level": "medium",
    "bloom_level": "áp dụng",
}
"""


class LLMMetadataGenerator:
    """Dùng OpenAI để tự động gắn metadata cho từng chunk.

    Metadata được sinh ra gồm: môn học, các chủ đề cụ thể,
    mức độ khó, cấp độ Bloom, có chứa code hay không.
    Tất cả metadata được viết bằng tiếng Việt.

    Class này sử dụng openai SDK để gọi OpenAI Chat Completions API
    trực tiếp, với response_format="json_object" để đảm bảo output
    luôn là JSON hợp lệ.

    Attributes:
        _client: openai.OpenAI instance.
        _model: Tên model OpenAI (VD: "gpt-4o-mini").
    """

    def __init__(self) -> None:
        """Khởi tạo LLMMetadataGenerator.

        Tạo OpenAI client từ API key trong Settings.
        """
        settings = get_settings()
        self._client = OpenAI(api_key=settings.openai_api_key)
        self._model = settings.openai_model

        logger.info(
            "LLMMetadataGenerator initialized | model=%s", self._model
        )

    def generate(self, chunk: Chunk) -> ChunkMetadata:
        """Gửi nội dung chunk lên OpenAI và nhận về metadata có cấu trúc.

        Xây dựng user prompt từ chunk content + section_title,
        gửi kèm system prompt, parse JSON response thành ChunkMetadata.

        Args:
            chunk: Chunk cần sinh metadata.

        Returns:
            ChunkMetadata chứa thông tin phân loại tự động bằng tiếng Việt.

        Raises:
            ValueError: Nếu OpenAI trả về JSON không hợp lệ hoặc thiếu trường.
        """
        # Xây user prompt
        user_prompt = self._build_user_prompt(chunk)

        # Gọi OpenAI API
        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.2,
                max_tokens=1024,
                response_format={"type": "json_object"},
            )
            raw_text = response.choices[0].message.content.strip()
        except Exception as exc:
            logger.error(
                "OpenAI API call failed | chunk_id=%s | error=%s",
                chunk.id, exc,
            )
            raise RuntimeError(
                f"OpenAI API call failed khi sinh metadata: {exc}"
            ) from exc

        # Parse JSON response → ChunkMetadata
        return self._parse_response(raw_text, chunk.id)

    def generate_batch(
        self,
        chunks: list[Chunk],
        delay: float = 0.5,
    ) -> list[ChunkMetadata]:
        """Sinh metadata cho nhiều chunk, gọi generate() lần lượt.

        Thêm delay giữa các request để tránh vượt rate limit của OpenAI API.
        Nếu một chunk lỗi, log warning và dùng metadata mặc định thay vì
        dừng toàn bộ batch.

        Args:
            chunks: Danh sách chunk cần sinh metadata.
            delay: Thời gian chờ giữa các request (giây). Mặc định 0.5s.

        Returns:
            Danh sách ChunkMetadata tương ứng với từng chunk đầu vào.
        """
        results: list[ChunkMetadata] = []

        for i, chunk in enumerate(chunks):
            try:
                metadata = self.generate(chunk)
                results.append(metadata)
                logger.debug(
                    "Metadata generated | %d/%d | chunk_id=%s | subject=%s",
                    i + 1, len(chunks), chunk.id, metadata.subject,
                )
            except (RuntimeError, ValueError) as exc:
                logger.warning(
                    "Fallback metadata | %d/%d | chunk_id=%s | error=%s",
                    i + 1, len(chunks), chunk.id, exc,
                )
                results.append(self._default_metadata(chunk))

            # Rate limit delay (trừ chunk cuối)
            if i < len(chunks) - 1:
                time.sleep(delay)

        logger.info(
            "Batch metadata done | total=%d | success=%d",
            len(chunks),
            sum(1 for r in results if r.subject != "Chưa xác định"),
        )
        return results

    @staticmethod
    def _build_user_prompt(chunk: Chunk) -> str:
        """Xây dựng user prompt từ chunk content và section title.

        Args:
            chunk: Chunk cần sinh metadata.

        Returns:
            Chuỗi user prompt gửi kèm system prompt cho OpenAI.
        """
        parts: list[str] = []

        if chunk.section_title:
            parts.append(f"Tiêu đề section: {chunk.section_title}")

        parts.append(f"Nội dung chunk:\n\n{chunk.content}")
        parts.append(f"Id môn học: {chunk.metadata.get("id_subject")}")
        parts.append(f"Chunk thuộc file: {chunk.doc_id}")

        return "\n\n".join(parts)

    @staticmethod
    def _parse_response(raw_text: str, chunk_id: str) -> ChunkMetadata:
        """Parse JSON response từ OpenAI thành ChunkMetadata.

        Xử lý các trường hợp OpenAI trả về markdown code block
        hoặc JSON thuần túy.

        Args:
            raw_text: Chuỗi text response từ OpenAI.
            chunk_id: ID của chunk (dùng cho log lỗi).

        Returns:
            ChunkMetadata đã parse thành công.

        Raises:
            ValueError: Nếu JSON không hợp lệ hoặc thiếu trường bắt buộc.
        """
        # Loại bỏ markdown code block nếu OpenAI vẫn trả về
        cleaned = raw_text
        if cleaned.startswith("```"):
            # Bỏ dòng đầu (```json) và dòng cuối (```)
            lines = cleaned.split("\n")
            cleaned = "\n".join(lines[1:-1])

        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error(
                "Invalid JSON from OpenAI | chunk_id=%s | raw=%s",
                chunk_id, raw_text[:200],
            )
            raise ValueError(
                f"OpenAI trả về JSON không hợp lệ cho chunk {chunk_id}: {exc}"
            ) from exc

        # Validate và tạo ChunkMetadata qua Pydantic
        try:
            return ChunkMetadata(**data)
        except Exception as exc:
            logger.error(
                "ChunkMetadata validation failed | chunk_id=%s | data=%s",
                chunk_id, data,
            )
            raise ValueError(
                f"Dữ liệu metadata không đúng schema cho chunk {chunk_id}: {exc}"
            ) from exc

    @staticmethod
    def _default_metadata(chunk: Chunk) -> ChunkMetadata:
        """Tạo metadata mặc định khi OpenAI API lỗi.

        Args:
            chunk: Chunk cần metadata mặc định.

        Returns:
            ChunkMetadata với giá trị fallback an toàn.
        """
        # Phát hiện code đơn giản bằng heuristic
        has_code = any(
            marker in chunk.content
            for marker in ("```", "def ", "class ", "import ", "function ", "void ")
        )

        return ChunkMetadata(
            subject="Chưa xác định",
            topics=["Chưa phân loại"],
            difficulty_level="medium",
            bloom_level="hiểu"
        )

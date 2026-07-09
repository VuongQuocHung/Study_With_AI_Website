"""Output guardrail — HẬU KIỂM câu trả lời QA sau khi đã stream xong.

Vì câu trả lời QA được stream token-by-token, ta KHÔNG thể "chặn" ở đây (nội
dung đã hiển thị cho người dùng rồi). Thay vào đó, guard chạy POST-HOC:

    1. Halu/grounding check — câu trả lời có được chunk nguồn hỗ trợ không.
    2. Moderation — output có nội dung không phù hợp không.

Kết quả dùng để: (a) LOG cho observability, và (b) NỐI thêm một dòng cảnh báo
vào cuối câu trả lời nếu phát hiện vấn đề (bật/tắt qua config).

=> KHÔNG ảnh hưởng TTFT / thời gian hiển thị câu trả lời. Chỉ giữ kết nối stream
mở thêm ~1-3s (thời gian chạy check) trước khi đóng. Hai check chạy ĐỒNG THỜI
(asyncio.gather) nên tổng thời gian ~= max(halu, moderation), không phải tổng.
"""

from __future__ import annotations

import asyncio
import random

from src.modules.content.core.config import get_settings
from src.modules.content.core.logger import get_logger
from src.modules.content.generation.hallucination_checker import (
    check_hallucination_async,
)
from src.modules.content.generation.openai_client import OpenAIClient
from src.modules.content.guardrails import messages
from src.modules.content.guardrails.citation_validator import validate_citations
from src.modules.content.guardrails.output_checks import (
    check_empty_or_truncated,
    check_prompt_leak,
)
from src.modules.content.guardrails.schemas import OutputVerdict
from src.modules.content.models.schemas import SearchResult

logger = get_logger(__name__)


class OutputGuard:
    """Hậu kiểm câu trả lời QA (halu check + moderation)."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client = OpenAIClient()

    @property
    def enabled(self) -> bool:
        """True nếu có BẤT KỲ check nào đang bật (LLM master HOẶC citation).

        Dùng để caller bỏ qua HOÀN TOÀN việc gọi check() khi tất cả đều tắt ->
        không tốn bất kỳ chi phí nào (kể cả việc gom câu trả lời để truyền vào).

        Lưu ý: citation validation là DETERMINISTIC (~0ms) nên bật độc lập với
        master switch của các check LLM (halu/moderation) đang tắt vì streaming.
        """
        return (
            self._settings.output_guardrail_enabled
            or self._settings.output_guard_validate_citations
            or self._settings.output_guard_detect_empty_truncation
            or self._settings.output_guard_detect_prompt_leak
        )

    async def check(
        self, answer: str, chunks: list[SearchResult]
    ) -> OutputVerdict:
        """Hậu kiểm một câu trả lời đã hoàn chỉnh.

        Args:
            answer: Câu trả lời đầy đủ (sau khi stream xong).
            chunks: Các chunk đã dùng làm context để sinh answer.

        Returns:
            OutputVerdict — luôn "non-blocking"; warning_message chứa cảnh báo
            cần nối vào cuối câu trả lời (rỗng nếu không có vấn đề / tắt append).
        """
        issues: list[str] = []
        warning_parts: list[str] = []

        # ── 1. Các check DETERMINISTIC (~0ms) ───────────────────────────────
        # Chạy ĐỘC LẬP với master switch LLM vì chi phí ~0 và không dính vấn đề
        # streaming.

        # 1a. Citation: bắt model bịa số chunk ([7] khi chỉ có 5 chunk).
        if self._settings.output_guard_validate_citations:
            cit = validate_citations(answer, chunks)
            if not cit.valid:
                issues.append(f"bad_citation={sorted(cit.invalid_numbers)}")
                warning_parts.append(messages.OUTPUT_BAD_CITATION)

        # 1b. Empty/truncation: câu trả lời rỗng -> thay bằng fallback; nghi bị
        # cắt -> nối gợi ý "tiếp tục". Empty được ưu tiên hơn truncated.
        if self._settings.output_guard_detect_empty_truncation:
            is_empty, is_truncated = check_empty_or_truncated(answer)
            if is_empty:
                issues.append("empty")
                warning_parts.append(messages.OUTPUT_EMPTY)
            elif is_truncated:
                issues.append("truncated")
                warning_parts.append(messages.OUTPUT_TRUNCATED)

        # 1c. Prompt leak: đoạn system prompt lọt vào output (dấu hiệu injection
        # thành công). Chỉ LOG để cảnh báo/giám sát — KHÔNG nối cảnh báo cho user
        # (nội dung đã hiển thị rồi, thêm cảnh báo chỉ gây bối rối).
        if self._settings.output_guard_detect_prompt_leak:
            leaked = check_prompt_leak(answer)
            if leaked:
                issues.append(f"prompt_leak={leaked}")

        # ── 2. Check LLM (halu + moderation) — CHỈ khi master switch bật ─────
        # Mặc định TẮT vì streaming khiến chúng chỉ chạy được post-hoc.
        grounded = True
        mod_flagged = False
        mod_categories: list[str] = []
        if self._settings.output_guardrail_enabled:
            # Halu: có bật + có nguồn đối chiếu + trúng mẫu ngẫu nhiên (sampling).
            run_halu = (
                self._settings.output_guard_use_hallucination
                and bool(chunks)
                and random.random()
                < self._settings.output_guard_hallucination_sample_rate
            )
            run_mod = self._settings.output_guard_use_moderation

            # Chạy 2 check LLM ĐỒNG THỜI (không cộng dồn latency).
            halu_task = (
                asyncio.create_task(self._grounding(answer, chunks))
                if run_halu
                else None
            )
            mod_task = (
                asyncio.create_task(self._moderate(answer)) if run_mod else None
            )

            grounded = await halu_task if halu_task else True
            mod_flagged, mod_categories = (
                await mod_task if mod_task else (False, [])
            )

            if not grounded:
                issues.append("hallucination")
                warning_parts.append(messages.OUTPUT_UNVERIFIED)
            if mod_flagged:
                issues.append(f"moderation={mod_categories}")
                warning_parts.append(messages.OUTPUT_FLAGGED)

        # Luôn LOG kết quả để quan sát chất lượng output theo thời gian.
        if issues:
            logger.warning(
                "output_guard issues=%s | grounded=%s | mod_flagged=%s "
                "| answer_len=%d",
                issues, grounded, mod_flagged, len(answer),
            )
        else:
            logger.info(
                "output_guard clean | llm_checks=%s | answer_len=%d",
                self._settings.output_guardrail_enabled, len(answer),
            )

        # Chỉ nối cảnh báo khi config cho phép; nếu không -> thuần observability.
        warning_message = (
            "".join(warning_parts)
            if self._settings.output_guard_append_warning
            else ""
        )

        return OutputVerdict(
            grounded=grounded,
            moderation_flagged=mod_flagged,
            flagged_categories=mod_categories,
            issues=issues,
            warning_message=warning_message,
        )

    # ── Internal helpers ────────────────────────────────────────────────────

    async def _grounding(self, answer: str, chunks: list[SearchResult]) -> bool:
        """Halu check -> True nếu được nguồn hỗ trợ. Lỗi -> True (fail-open)."""
        return await check_hallucination_async(answer, chunks)

    async def _moderate(self, text: str) -> tuple[bool, list[str]]:
        """Moderation -> (flagged, categories). Lỗi -> (False, []) (fail-open)."""
        try:
            return await self._client.moderate(
                text, model=self._settings.guardrail_moderation_model
            )
        except RuntimeError as exc:
            logger.warning("output_guard moderation failed, skipping | error=%s", exc)
            return False, []

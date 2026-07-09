from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncGenerator
from pathlib import Path
from uuid import uuid4

from src.modules.content.core.config import PROJECT_ROOT
from src.modules.content.core.logger import get_logger
from src.modules.content.generation.generation_pipeline import GenerationPipeline
from src.modules.content.guardrails import InputGuard, OutputGuard
from src.modules.content.history.models import ChatMessage, ChatRole
from src.modules.content.history.repository import ChatHistoryRepository
from src.modules.content.ingestion.pipeline import IngestionPipeline
from src.modules.content.models.schemas import AssessmentResult, Quiz, StudyMaterials, StudyPackage
from src.modules.content.output.content_generator import generate_spaced_repetition_plan
from src.modules.content.output.flashcard_generator import generate_flashcards
from src.modules.content.output.quiz_generator import generate_quiz
from src.modules.content.retrieval.retrieval_pipeline import RetrievalPipeline
from src.modules.content.student.assessment import evaluate_quiz
from src.modules.content.student.profile import StudentProfile

logger = get_logger(__name__)

# Nơi lưu profile từng sinh viên dưới dạng file JSON
_PROFILES_DIR = PROJECT_ROOT / "data" / "profiles"
_HISTORY_CONTEXT_MESSAGES = 10


class RAGEngine:
    """Facade trung tam. Diem vao duy nhat cho tang UI/API.

    Ket noi tat ca pipelines lai va cung cap interface don gian.

    Cach dung:
        engine = RAGEngine()
        engine.ingest("bai_giang.pdf")
        answer = engine.answer("sv_01", "Cay nhi phan la gi?")
        package = engine.create_study_package("sv_01", "cay nhi phan")
    """

    def __init__(self) -> None:
        """Khoi tao RAGEngine.

        Tao IngestionPipeline, RetrievalPipeline, GenerationPipeline
        va cac component output.
        """
        self._ingestion = IngestionPipeline()
        self._retrieval = RetrievalPipeline()
        self._generation = GenerationPipeline()
        self._history = ChatHistoryRepository()
        self._input_guard = InputGuard()
        self._output_guard = OutputGuard()

        logger.info("RAGEngine initialized")

    def ingest(self, file_path: str) -> None:
        """Nap mot tai lieu vao knowledge base.

        Goi IngestionPipeline.run() de load, chunk, embed va luu vao Qdrant.

        Args:
            file_path: Duong dan den file can ingest (.pdf hoac .md).

        Raises:
            FileNotFoundError: Neu file khong ton tai.
            ValueError: Neu dinh dang file khong duoc ho tro.
        """
        self._ingestion.run(file_path)

    # def answer(self, student_id: str, question: str) -> str:
    #     """Sync answer cũ. Dùng answer_stream()."""

    async def answer_stream(
        self,
        student_id: str,
        question: str,
        session_id: str | None = None,
    ) -> AsyncGenerator[str, None]:
        """Tra loi cau hoi cua sinh vien bang RAG theo dang token stream."""
        start = time.perf_counter()
        session_id = session_id or str(uuid4())
        profile = await asyncio.to_thread(self._load_or_create_profile, student_id)

        conversation_history = await self._load_history_safely(
            student_id=student_id,
            session_id=session_id,
        )
        await self._save_message_safely(
            student_id=student_id,
            session_id=session_id,
            role="user",
            content=question,
        )

        # ── Input guardrail (chỉ cho QA) ────────────────────────────────────
        # Chặn câu hỏi rỗng/quá dài, prompt-injection, nội dung nguy hiểm và
        # câu ngoài phạm vi học tập TRƯỚC khi tốn chi phí retrieval/generation.
        verdict = await self._input_guard.check(question)
        if not verdict.allowed:
            logger.info(
                "answer_stream blocked by guardrail | student=%s | session=%s "
                "| category=%s | reason=%s",
                student_id, session_id, verdict.category.value, verdict.reason,
            )
            yield verdict.refusal_message
            await self._save_message_safely(
                student_id=student_id,
                session_id=session_id,
                role="assistant",
                content=verdict.refusal_message,
                is_complete=True,
            )
            return

        retrieval_start = time.perf_counter()
        chunks = await self._retrieval.retrieve_async(question, profile)
        retrieval_ms = (time.perf_counter() - retrieval_start) * 1000.0

        ttft_ms: float | None = None
        answer_parts: list[str] = []
        completed = False
        try:
            async for token in self._generation.generate_answer_stream(
                question,
                chunks,
                profile,
                conversation_history=conversation_history,
            ):
                if ttft_ms is None:
                    ttft_ms = (time.perf_counter() - start) * 1000.0
                answer_parts.append(token)
                yield token
            completed = True

            # ── Output guardrail (HẬU KIỂM, post-hoc) ───────────────────────
            # TẮT MẶC ĐỊNH: do stream token-by-token, halu/moderation chỉ chạy
            # được sau khi câu trả lời đã hiển thị -> không chặn được, chỉ cảnh
            # báo. Khi tắt (enabled=False) thì bỏ qua HOÀN TOÀN ở đây, không gọi
            # check, không tốn quota, không giữ stream mở thêm.
            # Bật lại: đặt output_guardrail_enabled=True trong config.
            if self._output_guard.enabled:
                # Gọi cả khi answer rỗng để empty-detection nối được fallback.
                answer_so_far = "".join(answer_parts)
                out_verdict = await self._output_guard.check(
                    answer=answer_so_far, chunks=chunks
                )
                # Nối cảnh báo/fallback vào cuối câu trả lời (và lưu kèm vào
                # history để phần xem lại session khớp với những gì user đã thấy).
                if out_verdict.warning_message:
                    answer_parts.append(out_verdict.warning_message)
                    yield out_verdict.warning_message
        finally:
            answer = "".join(answer_parts)
            if answer:
                await self._save_message_safely(
                    student_id=student_id,
                    session_id=session_id,
                    role="assistant",
                    content=answer,
                    is_complete=completed,
                )

        logger.info(
            "answer_stream complete | student=%s | session=%s | chunks=%d | "
            "retrieval=%.1fms | ttft=%.1fms | total=%.1fms",
            student_id, session_id, len(chunks), retrieval_ms,
            ttft_ms if ttft_ms is not None else -1.0,
            (time.perf_counter() - start) * 1000.0,
        )

    def create_study_package(self, student_id: str, topic: str) -> StudyPackage:
        """Sinh toan bo goi hoc tap cho mot chu de.

        Luong xu ly:
            1. Retrieve chunks lien quan den topic
            2. Sinh study_notes tu chunks
            3. Sinh flashcards tu study_notes
            4. Sinh quiz theo level cua sinh vien
            5. Lap lich spaced repetition

        Args:
            student_id: Dinh danh cua sinh vien.
            topic: Chu de can tao goi hoc tap.

        Returns:
            StudyPackage gom: study_notes, flashcards, quiz,
            spaced_repetition_plan.
        """
        start = time.perf_counter()
        profile = self._load_or_create_profile(student_id)
        chunks = asyncio.run(self._retrieval.retrieve_async(topic, profile, top_k=30))

        study_notes = self._generation.generate_study_content(topic, chunks, profile)
        flashcards = generate_flashcards(study_notes, topic)
        quiz = generate_quiz(topic, profile, chunks)

        # Lập lịch ôn tập cho topic hiện tại + các topic sinh viên còn yếu
        review_topics = list(dict.fromkeys([topic, *profile.get_weak_topics()]))
        spaced_repetition_plan = generate_spaced_repetition_plan(
            review_topics, profile
        )

        logger.info(
            "Study package created | student=%s | topic=%s | "
            "flashcards=%d | quiz_questions=%d | latency=%.1fms",
            student_id, topic, len(flashcards), len(quiz.questions),
            (time.perf_counter() - start) * 1000.0,
        )

        return StudyPackage(
            study_notes=study_notes,
            flashcards=flashcards,
            quiz=quiz,
            spaced_repetition_plan=spaced_repetition_plan,
        )

    def create_study_materials(self, student_id: str, topic: str) -> StudyMaterials:
        """Sinh nội dung lý thuyết và flashcard cho một chủ đề, chưa sinh quiz."""
        start = time.perf_counter()
        profile = self._load_or_create_profile(student_id)
        chunks = asyncio.run(self._retrieval.retrieve_async(topic, profile, top_k=30))

        study_notes = self._generation.generate_study_content(topic, chunks, profile)
        flashcards = generate_flashcards(study_notes, topic)

        logger.info(
            "Study materials created | student=%s | topic=%s | "
            "flashcards=%d | latency=%.1fms",
            student_id, topic, len(flashcards), (time.perf_counter() - start) * 1000.0,
        )

        return StudyMaterials(
            study_notes=study_notes,
            flashcards=flashcards,
        )

    def run_assessment(
        self, student_id: str, quiz: Quiz, answers: list[int]
    ) -> AssessmentResult:
        """Cham bai danh gia va cap nhat StudentProfile.

        Luong xu ly:
            1. Cham diem quiz
            2. Cap nhat ability_level va weak_topics trong profile
            3. Luu profile

        Args:
            student_id: Dinh danh cua sinh vien.
            quiz: Quiz object chua de bai va dap an dung.
            answers: Danh sach index dap an sinh vien chon.

        Returns:
            AssessmentResult voi score, weak_topics, ability_level moi.
        """
        profile = self._load_or_create_profile(student_id)
        result = evaluate_quiz(quiz, answers)

        profile.update_from_assessment(result)
        profile.record_study_session(quiz.topic, result.total_score)
        profile.save(str(self._profile_path(student_id)))

        logger.info(
            "Assessment done | student=%s | topic=%s | score=%.2f | ability=%s",
            student_id, quiz.topic, result.total_score, result.ability_level,
        )

        return result

    # ── Internal helper ──────────────────────────────────────────────────

    def _profile_path(self, student_id: str) -> Path:
        """Trả về đường dẫn file JSON lưu profile của một sinh viên."""
        return _PROFILES_DIR / f"{student_id}.json"

    def _load_or_create_profile(self, student_id: str) -> StudentProfile:
        """Load profile đã lưu, hoặc tạo profile mới nếu chưa từng có.

        Args:
            student_id: Định danh sinh viên.

        Returns:
            StudentProfile đã load từ đĩa, hoặc profile mới mặc định.
        """
        profile_path = self._profile_path(student_id)

        if profile_path.is_file():
            try:
                return StudentProfile.load(str(profile_path))
            except ValueError as exc:
                logger.warning(
                    "Profile load failed, tạo profile mới | student=%s | error=%s",
                    student_id, exc,
                )

        return StudentProfile(student_id)

    async def _load_history_safely(
        self,
        *,
        student_id: str,
        session_id: str,
    ) -> list[ChatMessage]:
        """Đọc context hội thoại; lỗi Mongo không làm gián đoạn chatbot."""
        try:
            return await asyncio.to_thread(
                self._history.get_recent_messages,
                user_id=student_id,
                session_id=session_id,
                limit=_HISTORY_CONTEXT_MESSAGES,
            )
        except Exception as exc:
            logger.error(
                "Chat history load failed | student=%s | session=%s | error=%s",
                student_id,
                session_id,
                exc,
            )
            return []

    async def _save_message_safely(
        self,
        *,
        student_id: str,
        session_id: str,
        role: ChatRole,
        content: str,
        is_complete: bool = True,
    ) -> None:
        """Ghi message qua worker thread để không block token stream."""
        try:
            await asyncio.to_thread(
                self._history.add_message,
                user_id=student_id,
                session_id=session_id,
                role=role,
                content=content,
                is_complete=is_complete,
            )
        except Exception as exc:
            logger.error(
                "Chat history save failed | student=%s | session=%s | "
                "role=%s | error=%s",
                student_id,
                session_id,
                role,
                exc,
            )

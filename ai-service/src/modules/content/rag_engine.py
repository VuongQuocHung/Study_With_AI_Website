from __future__ import annotations

from pathlib import Path

from src.modules.content.core.config import PROJECT_ROOT
from src.modules.content.core.logger import get_logger
from src.modules.content.generation.generation_pipeline import GenerationPipeline
from src.modules.content.ingestion.pipeline import IngestionPipeline
from src.modules.content.models.schemas import AssessmentResult, Quiz, StudyPackage
from src.modules.content.output.content_generator import generate_spaced_repetition_plan
from src.modules.content.output.flashcard_generator import generate_flashcards
from src.modules.content.output.quiz_generator import generate_quiz
from src.modules.content.retrieval.retrieval_pipeline import RetrievalPipeline
from src.modules.content.student.assessment import evaluate_quiz
from src.modules.content.student.profile import StudentProfile

logger = get_logger(__name__)

# Nơi lưu profile từng sinh viên dưới dạng file JSON
_PROFILES_DIR = PROJECT_ROOT / "data" / "profiles"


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

    def answer(self, student_id: str, question: str) -> str:
        """Tra loi cau hoi cua sinh vien bang RAG.

        Tu dong load StudentProfile theo student_id de ca nhan hoa cau tra loi.

        Luong xu ly:
            1. Load hoac tao StudentProfile
            2. RetrievalPipeline.retrieve() de tim chunks lien quan
            3. GenerationPipeline.generate_answer() de sinh cau tra loi
            4. Tra ve cau tra loi dang Markdown

        Args:
            student_id: Dinh danh cua sinh vien.
            question: Cau hoi can tra loi.

        Returns:
            Chuoi Markdown chua cau tra loi kem trich dan nguon.
        """
        profile = self._load_or_create_profile(student_id)
        chunks = self._retrieval.retrieve(question, profile)
        return self._generation.generate_answer(question, chunks, profile)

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
        profile = self._load_or_create_profile(student_id)
        chunks = self._retrieval.retrieve(topic, profile, top_k=30)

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
            "flashcards=%d | quiz_questions=%d",
            student_id, topic, len(flashcards), len(quiz.questions),
        )

        return StudyPackage(
            study_notes=study_notes,
            flashcards=flashcards,
            quiz=quiz,
            spaced_repetition_plan=spaced_repetition_plan,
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

from __future__ import annotations

from models.schemas import AssessmentResult, Quiz, StudyPackage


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
        pass

    def ingest(self, file_path: str) -> None:
        """Nap mot tai lieu vao knowledge base.

        Goi IngestionPipeline.run() de load, chunk, embed va luu vao Qdrant.

        Args:
            file_path: Duong dan den file can ingest (.pdf hoac .md).

        Raises:
            FileNotFoundError: Neu file khong ton tai.
            ValueError: Neu dinh dang file khong duoc ho tro.
        """
        pass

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
        pass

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
        pass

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
        pass

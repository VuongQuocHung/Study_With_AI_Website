from __future__ import annotations

from models.schemas import Quiz, SearchResult
from student.profile import StudentProfile


def generate_quiz(
    topic: str,
    profile: StudentProfile,
    chunks: list[SearchResult],
    n_questions: int = 10,
) -> Quiz:
    """Sinh de trac nghiem cho mot chu de, phan bo theo cap do Bloom.

    Phan bo cau hoi theo level:
    - beginner: 60% Remember/Understand, 40% Apply
    - intermediate: 30% Understand, 40% Apply, 30% Analyze
    - advanced: 20% Apply, 40% Analyze, 40% Evaluate

    Yeu cau Gemini tra ve JSON roi parse thanh Quiz object.

    Args:
        topic: Chu de chinh cua bai quiz.
        profile: Profile sinh vien de xac dinh phan bo Bloom.
        chunks: Danh sach chunk lien quan lam ngu canh.
        n_questions: So luong cau hoi can sinh. Mac dinh 10.

    Returns:
        Quiz object hoan chinh voi danh sach Question ben trong.

    Raises:
        ValueError: Neu Gemini tra ve JSON khong dung format.
    """
    pass


def evaluate_quiz(quiz: Quiz, answers: list[int]) -> dict:
    """Cham bai quiz va tra ve ket qua.

    Args:
        quiz: Quiz object chua dap an dung.
        answers: Index dap an sinh vien chon (0-3).

    Returns:
        Dict voi: score, correct_count, total, wrong_topics.

    Raises:
        ValueError: Neu so luong answers khong khop voi so cau hoi.
    """
    pass

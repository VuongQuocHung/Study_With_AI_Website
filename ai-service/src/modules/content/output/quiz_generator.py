from __future__ import annotations

import json
import uuid

from src.modules.content.core.logger import get_logger
from src.modules.content.generation.openai_client import OpenAIClient
from src.modules.content.generation.prompt_builder import build_quiz_prompt
from src.modules.content.models.schemas import Question, Quiz, SearchResult
from src.modules.content.student.profile import StudentProfile

logger = get_logger(__name__)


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

    Yeu cau OpenAI tra ve JSON roi parse thanh Quiz object.

    Args:
        topic: Chu de chinh cua bai quiz.
        profile: Profile sinh vien de xac dinh phan bo Bloom.
        chunks: Danh sach chunk lien quan lam ngu canh.
        n_questions: So luong cau hoi can sinh. Mac dinh 10.

    Returns:
        Quiz object hoan chinh voi danh sach Question ben trong.

    Raises:
        ValueError: Neu OpenAI tra ve JSON khong dung format.
    """
    prompt = build_quiz_prompt(topic, chunks, profile, n_questions)
    raw = OpenAIClient().generate(prompt, temperature=0.4)

    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        cleaned = "\n".join(lines[1:-1])

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        logger.error("Invalid JSON from quiz generation | raw=%s", raw[:200])
        raise ValueError(
            f"OpenAI trả về JSON không hợp lệ cho quiz: {exc}"
        ) from exc

    questions = [
        Question(
            text=item["text"],
            options=item["options"],
            correct_index=item["correct_index"],
            topic=item.get("topic", topic),
            bloom_level=item.get("bloom_level", "hiểu"),
            explanation=item.get("explanation", ""),
        )
        for item in data
    ]

    return Quiz(id=str(uuid.uuid4()), topic=topic, questions=questions)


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

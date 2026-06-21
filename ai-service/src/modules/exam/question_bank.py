"""Question Bank — đọc ngân hàng câu hỏi đánh giá năng lực từ JSON.

Ngân hàng nằm tại data/question_bank/assessment_bank.json, mỗi câu hỏi gắn
`topics` (có thể nhiều topic) theo đúng topic_id khai báo trong
`src/modules/bkt/bkt_topics.json`, để kết quả làm bài có thể đẩy thẳng vào
BKT (StudentTracker.record_response) theo từng topic.
"""

from __future__ import annotations

import json
import random
from functools import lru_cache
from pathlib import Path
from typing import Optional

_BANK_PATH = (
    Path(__file__).resolve().parent.parent.parent.parent
    / "data" / "question_bank" / "assessment_bank.json"
)


@lru_cache(maxsize=1)
def _load_bank() -> dict:
    with open(_BANK_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def list_subjects() -> list[dict]:
    """Danh sách môn học có trong ngân hàng (key + tên hiển thị)."""
    bank = _load_bank()
    return [
        {"subject": key, "name": data["name"], "total_questions": len(data["questions"])}
        for key, data in bank["subjects"].items()
    ]


def get_questions(subject: str) -> list[dict]:
    """Toàn bộ câu hỏi (đầy đủ, kèm đáp án đúng) của một môn học.

    Raises:
        KeyError: Nếu `subject` không tồn tại trong ngân hàng.
    """
    bank = _load_bank()
    return bank["subjects"][subject]["questions"]


def get_assessment(subject: str, limit: Optional[int] = None, shuffle: bool = True) -> list[dict]:
    """Lấy đề đánh giá năng lực cho một môn học, đã ẩn đáp án đúng/giải thích.

    Dùng để trả về cho frontend trước khi sinh viên làm bài — không được
    lộ đáp án đúng. Nếu `limit` nhỏ hơn tổng số câu, lấy mẫu ngẫu nhiên
    nhưng vẫn ưu tiên trải đều theo topic để không bỏ sót chủ đề nào.
    """
    questions = list(get_questions(subject))
    if shuffle:
        random.shuffle(questions)
    if limit is not None and limit < len(questions):
        questions = questions[:limit]

    return [
        {
            "id": q["id"],
            "subject": q["subject"],
            "topics": q["topics"],
            "question": q["question"],
            "options": q["options"],
            "difficulty": q["difficulty"],
        }
        for q in questions
    ]


def grade_answers(subject: str, answers: list[dict]) -> list[dict]:
    """Chấm điểm danh sách câu trả lời, trả về kết quả kèm topics để cập nhật BKT.

    Args:
        subject: Khóa môn học (ví dụ "ctdl_gt").
        answers: List dict {"question_id": str, "selected": "A"|"B"|"C"|"D"}.

    Returns:
        List dict {question_id, topics, is_correct, correct_answer, explanation}.
        Câu hỏi không tìm thấy trong ngân hàng sẽ bị bỏ qua.
    """
    by_id = {q["id"]: q for q in get_questions(subject)}
    results = []

    for ans in answers:
        question = by_id.get(ans["question_id"])
        if question is None:
            continue

        is_correct = ans["selected"].strip().upper() == question["correct_answer"]
        results.append(
            {
                "question_id": question["id"],
                "topics": question["topics"],
                "is_correct": is_correct,
                "correct_answer": question["correct_answer"],
                "explanation": question["explanation"],
            }
        )

    return results

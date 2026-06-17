"""Exam Question Generator — Generate exam questions using LLM."""

import json
from typing import List

from src.core.llm_client import generate_text
from src.core.schemas import ExamGenerateRequest, GeneratedQuestion, ExamGenerateResponse
EXAM_GENERATION_PROMPT = """Tạo {num_questions} câu hỏi trắc nghiệm cho:

Môn học: {subject}
Chủ đề: {topic}
Mức độ khó: {difficulty}
Loại: {question_type}

Yêu cầu cho MỖI câu hỏi:
1. Câu hỏi rõ ràng, không mập mờ
2. 4 đáp án (A, B, C, D), chỉ 1 đáp án đúng
3. Đáp án nhiễu phải hợp lý (không quá rõ ràng sai)
4. Giải thích tại sao đáp án đúng là đúng
5. Phân loại theo Bloom's Taxonomy (remember/understand/apply/analyze)

Format JSON:
[
  {{
    "question": "...",
    "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
    "correct_answer": "A",
    "explanation": "...",
    "bloom_level": "understand"
  }}
]"""


async def generate_exam(request: ExamGenerateRequest) -> ExamGenerateResponse:
    """Generate exam questions for a topic using LLM.

    Args:
        request: ExamGenerateRequest with subject, topic, difficulty, count

    Returns:
        ExamGenerateResponse with generated questions
    """
    prompt = EXAM_GENERATION_PROMPT.format(
        subject=request.subject,
        topic=request.topic,
        difficulty=request.difficulty.value,
        question_type=request.question_type.value,
        num_questions=request.num_questions,
    )

    raw = await generate_text(
        prompt=prompt,
        system="Bạn là chuyên gia ra đề thi CNTT. Tạo câu hỏi chất lượng cao, đúng format JSON.",
        max_tokens=4096,
        temperature=0.8,
    )

    questions = _parse_questions(raw, request.topic)

    return ExamGenerateResponse(
        subject=request.subject,
        topic=request.topic,
        questions=questions,
        metadata={
            "difficulty": request.difficulty.value,
            "requested": request.num_questions,
            "generated": len(questions),
        },
    )


def _parse_questions(raw: str, topic: str) -> List[GeneratedQuestion]:
    """Parse LLM output into structured questions."""
    try:
        # Extract JSON from response
        start = raw.find("[")
        end = raw.rfind("]") + 1
        if start == -1 or end == 0:
            return []

        data = json.loads(raw[start:end])
        questions = []
        for item in data:
            questions.append(
                GeneratedQuestion(
                    question=item.get("question", ""),
                    options=item.get("options", []),
                    correct_answer=item.get("correct_answer", "A"),
                    explanation=item.get("explanation", ""),
                    difficulty=0.0,  # Will be calibrated by BKT data
                    topic=topic,
                    bloom_level=item.get("bloom_level"),
                )
            )
        return questions
    except (json.JSONDecodeError, KeyError):
        return []

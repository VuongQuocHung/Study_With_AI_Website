"""Exam API Router — Exam generation endpoints."""

from fastapi import APIRouter
from src.core.schemas import ExamGenerateRequest, ExamGenerateResponse
from src.modules.exam.generator import generate_exam

router = APIRouter()


@router.post("/generate", response_model=ExamGenerateResponse)
async def generate_exam_questions(request: ExamGenerateRequest):
    """Generate exam questions for a topic.

    Uses LLM to create multiple-choice questions when
    the question bank is insufficient.
    """
    return await generate_exam(request)

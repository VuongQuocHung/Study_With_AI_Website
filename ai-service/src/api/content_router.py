"""Content API Router — Content generation and Q&A endpoints."""

import sys
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool

from src.core.schemas import QARequest, QAResponse, StudyPackageRequest
from src.modules.bkt.topic_labels import get_topic_label

# content/rag_engine.py và các module nó import (core.config, generation.*,
# retrieval.*...) dùng import kiểu bare, giả định cwd nằm trong modules/content
# (giống cách main.py CLI chạy). Thêm thư mục này vào sys.path để import được
# từ context của FastAPI app (chạy bằng `uvicorn src.main:app` ở ai-service/).
_CONTENT_DIR = Path(__file__).resolve().parent.parent / "modules" / "content"
if str(_CONTENT_DIR) not in sys.path:
    sys.path.insert(0, str(_CONTENT_DIR))

from rag_engine import RAGEngine  # noqa: E402
from models.schemas import StudyPackage  # noqa: E402

router = APIRouter()


@lru_cache(maxsize=1)
def _get_engine() -> RAGEngine:
    return RAGEngine()


@router.post("/generate", response_model=StudyPackage)
async def generate_content(request: StudyPackageRequest):
    """Sinh nội dung ôn tập + quiz + flashcard cho một topic (BKT topic_id).

    `topic_id` được resolve sang tên hiển thị tiếng Việt (topic_labels.py)
    trước khi đưa vào RAGEngine — RAGEngine.create_study_package() vốn nhận
    một chuỗi chủ đề tự do để retrieve + làm prompt, không biết về taxonomy
    topic_id của BKT.
    """
    engine = _get_engine()
    topic_label = get_topic_label(request.topic_id)
    return await run_in_threadpool(engine.create_study_package, request.student_id, topic_label)


@router.post("/ask", response_model=QAResponse)
async def ask_question(request: QARequest):
    """Answer a student's question using RAG."""
    engine = _get_engine()
    answer = await run_in_threadpool(engine.answer, request.student_id, request.question)
    return QAResponse(answer=answer)

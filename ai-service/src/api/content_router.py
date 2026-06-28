"""Content API Router — Content generation and Q&A endpoints."""

import sys
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter
from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool

from src.core.schemas import QARequest, QAResponse, StudyPackageRequest
from src.modules.bkt.repository import BKTRepository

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


@lru_cache(maxsize=1)
def _get_repository() -> BKTRepository:
    return BKTRepository()


@router.post("/generate", response_model=StudyPackage)
async def generate_content(request: StudyPackageRequest):
    """Sinh nội dung ôn tập + quiz + flashcard cho một topic (BKT topic_id).

    `topic_id` được resolve sang `topics.name` trong MongoDB trước khi đưa
    vào RAGEngine. MongoDB là source of truth cho taxonomy topic.
    """
    engine = _get_engine()
    repository = _get_repository()
    topic_name = await run_in_threadpool(repository.get_topic_name, request.topic_id)
    if topic_name is None:
        raise HTTPException(
            status_code=404,
            detail=f"Không tìm thấy topic trong MongoDB: {request.topic_id}",
        )

    return await run_in_threadpool(engine.create_study_package, request.student_id, topic_name)


@router.post("/ask", response_model=QAResponse)
async def ask_question(request: QARequest):
    """Answer a student's question using RAG."""
    engine = _get_engine()
    answer = await run_in_threadpool(engine.answer, request.student_id, request.question)
    return QAResponse(answer=answer)

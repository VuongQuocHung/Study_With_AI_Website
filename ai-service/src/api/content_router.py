"""Content API Router — Content generation and Q&A endpoints."""

from functools import lru_cache

from fastapi import APIRouter
from fastapi import HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from src.core.schemas import QARequest, StudyPackageRequest
from src.modules.bkt.repository import BKTRepository
from src.modules.content.models.schemas import StudyPackage
from src.modules.content.rag_engine import RAGEngine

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


@router.post("/ask")
async def ask_question(request: QARequest):
    """Answer a student's question using RAG token streaming."""
    engine = _get_engine()
    return StreamingResponse(
        engine.answer_stream(request.student_id, request.question),
        media_type="text/plain; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )

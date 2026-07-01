"""API BKT mới dùng MongoDB Atlas làm source of truth."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool

from src.modules.bkt.schemas import BKTAttemptResult
from src.modules.bkt.tracker import BKTAttemptProcessor

router = APIRouter()


@router.post(
    "/exam-attempts/{exam_attempt_id}/process",
    response_model=BKTAttemptResult,
)
async def process_exam_attempt_bkt(exam_attempt_id: str) -> BKTAttemptResult:
    """Chạy BKT cho một bài làm đã submit hoặc timed out.

    Endpoint này đọc document trong `exam_attempts`, lấy `answers`, cập nhật
    từng topic trong `user_topic_states`, rồi trả về danh sách topic vừa đổi.
    """
    try:
        return await run_in_threadpool(
            lambda: BKTAttemptProcessor().process_attempt(exam_attempt_id)
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

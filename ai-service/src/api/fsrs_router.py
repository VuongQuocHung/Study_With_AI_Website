"""API FSRS mới dùng `user_topic_states.fsrs` trong MongoDB."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool

from src.modules.fsrs.models import Rating
from src.modules.fsrs.schemas import (
    FSRSInitFromBKTRequest,
    FSRSInitFromBKTResponse,
    FSRSReviewRequest,
    FSRSTopicSchedule,
    FSRSDueTopicsResponse,
    StudyPlanResponse,
    CourseProgressResponse,
    StudySessionCompleteItemRequest,
    StudySessionResponse,
)
from src.modules.fsrs.service import FSRSService

router = APIRouter()


@router.post("/review", response_model=FSRSTopicSchedule)
async def review_topic(request: FSRSReviewRequest) -> FSRSTopicSchedule:
    """Cập nhật lịch ôn sau một review thật của sinh viên."""
    return await run_in_threadpool(
        lambda: FSRSService().review_topic(
            user_id=request.user_id,
            course_id=request.course_id,
            topic_id=request.topic_id,
            rating=Rating(request.rating),
            reviewed_at=request.reviewed_at,
        )
    )


@router.post("/initialize-from-bkt", response_model=FSRSInitFromBKTResponse)
async def initialize_from_bkt(
    request: FSRSInitFromBKTRequest,
) -> FSRSInitFromBKTResponse:
    """Khởi tạo lịch ôn gần/xa dựa trên mastery_level từ BKT."""
    return await run_in_threadpool(
        lambda: FSRSService().initialize_from_bkt(
            user_id=request.user_id,
            course_id=request.course_id,
        )
    )


@router.get("/due-topics", response_model=FSRSDueTopicsResponse)
async def get_due_topics(
    user_id: str,
    course_id: str | None = None,
    limit: int = 20,
) -> FSRSDueTopicsResponse:
    """Lấy danh sách topic đã tới hạn ôn."""
    return await run_in_threadpool(
        lambda: FSRSService().get_due_topics(
            user_id=user_id,
            course_id=course_id,
            limit=limit,
        )
    )


@router.get("/study-plan/{student_id}", response_model=StudyPlanResponse)
async def get_study_plan(student_id: str) -> StudyPlanResponse:
    """Lấy lộ trình ôn tập cá nhân hóa cho sinh viên.

    Đọc tất cả user_topic_states, phân loại thành:
    - scheduled: topic yếu/trung bình/tốt → cần ôn, có lịch FSRS
    - optional: topic rất tốt/thành thạo → đã chắc, ôn thêm nếu muốn
    """
    return await run_in_threadpool(
        lambda: FSRSService().get_study_plan(user_id=student_id)
    )


@router.get("/study-session/{student_id}", response_model=StudySessionResponse)
async def get_study_session(
    student_id: str,
    course_id: str | None = None,
    daily_limit: int | None = None,
    preview_limit: int | None = None,
    optional_limit: int | None = None,
) -> StudySessionResponse:
    """Lấy hoặc tạo phiên ôn tập hôm nay.

    Topic chưa tới hạn có thể xuất hiện trong response với `is_available=false`
    và `status=locked`, nhưng không được complete.
    """
    return await run_in_threadpool(
        lambda: FSRSService().get_or_create_study_session(
            user_id=student_id,
            course_id=course_id,
            daily_limit=daily_limit,
            preview_limit=preview_limit,
            optional_limit=optional_limit,
        )
    )


@router.post(
    "/study-session/{session_id}/items/{topic_id}/complete",
    response_model=StudySessionResponse,
)
async def complete_study_session_item(
    session_id: str,
    topic_id: str,
    request: StudySessionCompleteItemRequest,
) -> StudySessionResponse:
    """Hoàn thành một topic trong session; chặn topic chưa tới hạn."""
    try:
        return await run_in_threadpool(
            lambda: FSRSService().complete_study_session_item(
                session_id=session_id,
                topic_id=topic_id,
                rating=Rating(request.rating) if request.rating else None,
                reviewed_at=request.reviewed_at,
            )
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/course-progress/{student_id}", response_model=CourseProgressResponse)
async def get_course_progress(student_id: str) -> CourseProgressResponse:
    """Lấy tiến độ hoàn thành từng môn học cho dashboard.

    Đếm số topic có mastery_level = "very_good" hoặc "excellent"
    chia cho tổng số topic → ra phần trăm hoàn thành mỗi course.
    """
    return await run_in_threadpool(
        lambda: FSRSService().get_course_progress(user_id=student_id)
    )

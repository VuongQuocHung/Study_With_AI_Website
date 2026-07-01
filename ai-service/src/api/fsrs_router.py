"""API FSRS mới dùng `user_topic_states.fsrs` trong MongoDB."""

from __future__ import annotations

from fastapi import APIRouter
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


@router.get("/course-progress/{student_id}", response_model=CourseProgressResponse)
async def get_course_progress(student_id: str) -> CourseProgressResponse:
    """Lấy tiến độ hoàn thành từng môn học cho dashboard.

    Đếm số topic có mastery_level = "very_good" hoặc "excellent"
    chia cho tổng số topic → ra phần trăm hoàn thành mỗi course.
    """
    return await run_in_threadpool(
        lambda: FSRSService().get_course_progress(user_id=student_id)
    )


"""Assessment API Router — đề đánh giá năng lực đầu vào cho BKT.

Luồng dùng:
    1. GET  /subjects           → danh sách 4 môn học có đề.
    2. GET  /{subject}          → lấy đề (câu hỏi, không có đáp án đúng).
    3. POST /submit             → nộp bài, chấm điểm, cập nhật BKT theo
       từng topic (record_response), đồng bộ lịch ôn FSRS cho các topic
       Yếu/Trung bình (xem fsrs/bkt_bridge.sync_reviewed_skills), rồi trả
       về mastery mới để dashboard/quiz/flashcard ở frontend dùng tiếp.
"""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from src.core.schemas import (
    AssessmentResponse, AssessmentSubjectInfo,
    AssessmentSubmitRequest, AssessmentSubmitResponse,
    AssessmentResultItem, SkillMastery,
)
from src.modules.bkt.registry import get_tracker
from src.modules.exam import question_bank
from src.modules.fsrs.bkt_bridge import sync_reviewed_skills
from src.modules.fsrs.registry import get_cards

router = APIRouter()


@router.get("/subjects", response_model=list[AssessmentSubjectInfo])
async def list_subjects():
    """Danh sách môn học có đề đánh giá năng lực."""
    return question_bank.list_subjects()


@router.get("/{subject}", response_model=AssessmentResponse)
async def get_assessment(
    subject: str,
    limit: Optional[int] = Query(default=None, ge=1, le=50),
):
    """Lấy đề đánh giá năng lực của một môn học (không lộ đáp án đúng)."""
    try:
        questions = question_bank.get_assessment(subject, limit=limit)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy môn học: {subject}")

    return AssessmentResponse(subject=subject, questions=questions)


@router.post("/submit", response_model=AssessmentSubmitResponse)
async def submit_assessment(request: AssessmentSubmitRequest):
    """Chấm bài đánh giá năng lực và cập nhật mastery BKT theo từng topic."""
    try:
        graded = question_bank.grade_answers(
            request.subject,
            [a.model_dump() for a in request.answers],
        )
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy môn học: {request.subject}")

    tracker = get_tracker(request.student_id)
    touched_skills: dict[str, SkillMastery] = {}

    for item in graded:
        for topic_id in item["topics"]:
            state = tracker.record_response(topic_id, item["is_correct"])
            model = tracker._models[topic_id]
            touched_skills[topic_id] = SkillMastery(
                skill_id=topic_id,
                p_mastery=round(state.p_mastery, 4),
                level=model.mastery_level(state),
                is_mastered=model.is_mastered(state),
                attempts=state.attempts,
                accuracy=round(state.correct / max(state.attempts, 1), 3),
                predict_correct=round(model.predict_correct(state), 4),
            )

    # BKT vừa có quan sát mới cho các topic này — đồng bộ lịch ôn FSRS ngay,
    # chỉ áp dụng cho topic Yếu/Trung bình (xem bkt_bridge.py).
    sync_reviewed_skills(tracker, get_cards(request.student_id), touched_skills.keys())

    correct_count = sum(1 for item in graded if item["is_correct"])
    score = round(correct_count / len(graded), 4) if graded else 0.0

    return AssessmentSubmitResponse(
        student_id=request.student_id,
        subject=request.subject,
        score=score,
        results=[AssessmentResultItem(**item) for item in graded],
        updated_skills=list(touched_skills.values()),
        weak_skills=[
            skill_id for skill_id in touched_skills
            if tracker.get_skill(skill_id).p_mastery < 0.4
        ],
    )

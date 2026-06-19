"""BKT API Router — Bayesian Knowledge Tracing endpoints."""

from fastapi import APIRouter
from src.core.schemas import (
    BKTUpdateRequest, BKTUpdateResponse,
    BKTDashboardResponse, SkillMastery,
)
from src.modules.bkt.registry import get_tracker as _get_tracker
from src.modules.fsrs.bkt_bridge import sync_reviewed_skills
from src.modules.fsrs.registry import get_cards

router = APIRouter()


@router.post("/update", response_model=BKTUpdateResponse)
async def update_mastery(request: BKTUpdateRequest):
    """Update skill mastery after student responses.

    Processes each response through BKT Bayesian update
    and returns updated mastery for affected skills.
    """
    tracker = _get_tracker(request.student_id)
    updated = []

    for resp in request.responses:
        state = tracker.record_response(resp.skill_id, resp.is_correct)
        model = tracker._models[resp.skill_id]
        updated.append(
            SkillMastery(
                skill_id=resp.skill_id,
                p_mastery=round(state.p_mastery, 4),
                level=model.mastery_level(state),
                is_mastered=model.is_mastered(state),
                attempts=state.attempts,
                accuracy=round(state.correct / max(state.attempts, 1), 3),
                predict_correct=round(model.predict_correct(state), 4),
            )
        )

    # Đồng bộ lịch ôn FSRS cho các skill Yếu/Trung bình vừa có quan sát mới.
    sync_reviewed_skills(tracker, get_cards(request.student_id), [r.skill_id for r in request.responses])

    return BKTUpdateResponse(
        student_id=request.student_id,
        updated_skills=updated,
        weak_skills=tracker.get_weak_skills(),
    )


@router.get("/dashboard/{student_id}", response_model=BKTDashboardResponse)
async def get_mastery_dashboard(student_id: str):
    """Get full mastery dashboard for a student.

    Returns mastery state for all tracked skills,
    priority review list, and overall mastery score.
    """
    tracker = _get_tracker(student_id)
    all_mastery = tracker.get_all_mastery()

    skills = [
        SkillMastery(
            skill_id=sid,
            p_mastery=data["p_mastery"],
            level=data["level"],
            is_mastered=data["is_mastered"],
            attempts=data["attempts"],
            accuracy=data["accuracy"],
            predict_correct=data["predict_correct"],
        )
        for sid, data in all_mastery.items()
    ]

    overall = (
        sum(s.p_mastery for s in skills) / len(skills)
        if skills else 0.0
    )

    return BKTDashboardResponse(
        student_id=student_id,
        skills=skills,
        priority_review=tracker.get_priority_review(),
        overall_mastery=round(overall, 4),
    )


@router.get("/predict/{student_id}/{skill_id}")
async def predict_next(student_id: str, skill_id: str):
    """Predict probability of correct answer on next attempt."""
    tracker = _get_tracker(student_id)
    state = tracker.get_skill(skill_id)
    model = tracker._models[skill_id]

    return {
        "student_id": student_id,
        "skill_id": skill_id,
        "p_mastery": round(state.p_mastery, 4),
        "predict_correct": round(model.predict_correct(state), 4),
        "is_mastered": model.is_mastered(state),
    }

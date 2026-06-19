"""FSRS API Router — Spaced repetition scheduling endpoints."""

from typing import Optional

from fastapi import APIRouter
from datetime import datetime
from src.core.schemas import ReviewRequest, ScheduleResponse, StudyPlanResponse
from src.modules.bkt.registry import get_tracker
from src.modules.fsrs.scheduler import FSRSScheduler
from src.modules.fsrs.registry import get_cards, get_card
from src.modules.fsrs.bkt_bridge import build_study_plan

router = APIRouter()
scheduler = FSRSScheduler()


@router.post("/review", response_model=ScheduleResponse)
async def process_review(request: ReviewRequest):
    """Process a flashcard review and return next schedule.

    Takes rating (1-4) and returns next review date,
    stability, difficulty, and retrievability.
    """
    card = get_card(request.student_id, request.card_id)
    card, log = scheduler.review(card, request.rating, request.review_date)
    get_cards(request.student_id)[request.card_id] = card

    retrievability = scheduler._retrievability(
        card.stability,
        (datetime.utcnow() - card.last_review).days if card.last_review else 0,
    )

    return ScheduleResponse(
        card_id=card.card_id,
        next_review=card.next_review or datetime.utcnow(),
        interval_days=card.scheduled_days,
        stability=round(card.stability, 3),
        difficulty=round(card.difficulty, 3),
        retrievability=round(retrievability, 3),
    )


@router.get("/due-cards")
async def get_due_cards(student_id: str, limit: int = 20):
    """Get cards due for review today, for a specific student."""
    now = datetime.utcnow()
    due = [
        {"card_id": c.card_id, "next_review": c.next_review, "state": c.state}
        for c in get_cards(student_id).values()
        if c.next_review and c.next_review <= now
    ]
    return {"student_id": student_id, "due_cards": due[:limit], "total": len(due)}


@router.get("/study-plan/{student_id}", response_model=StudyPlanResponse)
async def get_study_plan(student_id: str, subject: Optional[str] = None):
    """Lộ trình ôn tập của sinh viên, tổng hợp từ BKT + FSRS.

    - `scheduled`: topic Yếu/Trung bình — đã có lịch ôn cụ thể từ FSRS
      (được tính tại thời điểm BKT cập nhật gần nhất, xem assessment_router
      và bkt_router).
    - `optional`: topic Tốt/Thành thạo — không ép lịch, chỉ gợi ý ôn thêm;
      được đánh dấu `is_stale=True` nếu quá lâu không động tới (mặc định
      60 ngày) dù P(L) vẫn cao, vì BKT không tự suy giảm theo thời gian.
    """
    tracker = get_tracker(student_id)
    cards = get_cards(student_id)
    return build_study_plan(student_id, tracker, cards, subject=subject)

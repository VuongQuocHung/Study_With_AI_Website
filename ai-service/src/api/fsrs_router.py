"""FSRS API Router — Spaced repetition scheduling endpoints."""

from fastapi import APIRouter
from datetime import datetime
from src.core.schemas import ReviewRequest, ScheduleResponse
from src.modules.fsrs.scheduler import FSRSScheduler
from src.modules.fsrs.models import Card

router = APIRouter()
scheduler = FSRSScheduler()

# In-memory card store (replace with DB in production)
_cards: dict[str, Card] = {}


@router.post("/review", response_model=ScheduleResponse)
async def process_review(request: ReviewRequest):
    """Process a flashcard review and return next schedule.

    Takes rating (1-4) and returns next review date,
    stability, difficulty, and retrievability.
    """
    card = _cards.get(request.card_id, Card(card_id=request.card_id))
    card, log = scheduler.review(card, request.rating, request.review_date)
    _cards[request.card_id] = card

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
    """Get cards due for review today."""
    now = datetime.utcnow()
    due = [
        {"card_id": c.card_id, "next_review": c.next_review, "state": c.state}
        for c in _cards.values()
        if c.next_review and c.next_review <= now
    ]
    return {"student_id": student_id, "due_cards": due[:limit], "total": len(due)}

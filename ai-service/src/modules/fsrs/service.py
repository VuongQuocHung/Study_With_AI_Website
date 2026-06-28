"""Service FSRS thao tác với MongoDB."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from src.modules.bkt.repository import to_public_id
from src.modules.fsrs.models import FSRSState, Rating
from src.modules.fsrs.repository import FSRSRepository
from src.modules.fsrs.scheduler import FSRSScheduler
from src.modules.fsrs.schemas import (
    FSRSInitFromBKTResponse,
    FSRSTopicSchedule,
    FSRSDueTopicsResponse,
)


class FSRSService:
    """Điều phối review/init/due-list cho FSRS."""

    def __init__(
        self,
        repository: FSRSRepository | None = None,
        scheduler: FSRSScheduler | None = None,
    ) -> None:
        self.repository = repository or FSRSRepository()
        self.scheduler = scheduler or FSRSScheduler()

    def review_topic(
        self,
        *,
        user_id: str,
        course_id: str,
        topic_id: str,
        rating: Rating,
        reviewed_at: datetime | None = None,
    ) -> FSRSTopicSchedule:
        """Cập nhật FSRS sau một review thật của sinh viên."""
        doc = self.repository.get_user_topic_state(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
        )
        current = _state_from_doc(doc)
        next_state = self.scheduler.review(current, rating, reviewed_at)
        updated_at = _now_utc()

        self.repository.upsert_fsrs_state(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
            fsrs_payload=_state_to_payload(next_state),
            updated_at=updated_at,
        )

        return _schedule_from_state(user_id, course_id, topic_id, next_state)

    def initialize_from_bkt(self, *, user_id: str, course_id: str) -> FSRSInitFromBKTResponse:
        """Khởi tạo lịch ôn từ BKT mastery hiện có.

        Hàm này dùng sau khi BKT đã tạo/cập nhật `user_topic_states`. Những
        topic `weak/average/good` được đưa vào lịch ôn gần; topic optional
        được giữ không ép lịch.
        """
        docs = self.repository.find_states_for_course(user_id=user_id, course_id=course_id)
        initialized: list[FSRSTopicSchedule] = []
        now = _now_utc()

        for doc in docs:
            mastery_level = (doc.get("bkt") or {}).get("mastery_level")
            if mastery_level not in {"weak", "average", "good", "very_good", "excellent"}:
                continue

            current = _state_from_doc(doc)
            next_state = self.scheduler.init_from_mastery(current, mastery_level, now)
            topic_id = doc["topic_id"]

            self.repository.upsert_fsrs_state(
                user_id=doc["user_id"],
                course_id=doc["course_id"],
                topic_id=topic_id,
                fsrs_payload=_state_to_payload(next_state),
                updated_at=now,
            )
            initialized.append(
                _schedule_from_state(doc["user_id"], doc["course_id"], topic_id, next_state)
            )

        return FSRSInitFromBKTResponse(
            user_id=user_id,
            course_id=course_id,
            initialized_topics=initialized,
        )

    def get_due_topics(
        self,
        *,
        user_id: str,
        course_id: str | None = None,
        limit: int = 20,
    ) -> FSRSDueTopicsResponse:
        """Lấy danh sách topic đã tới hạn ôn."""
        now = _now_utc()
        docs = self.repository.find_due_states(
            user_id=user_id,
            course_id=course_id,
            now=now,
            limit=limit,
        )
        topics = [
            _schedule_from_state(
                doc["user_id"],
                doc["course_id"],
                doc["topic_id"],
                _state_from_doc(doc),
            )
            for doc in docs
        ]
        return FSRSDueTopicsResponse(
            user_id=user_id,
            course_id=course_id,
            due_topics=topics,
            total=len(topics),
        )


def _state_from_doc(doc: dict | None) -> FSRSState:
    """Chuyển document MongoDB thành FSRSState."""
    if not doc:
        return FSRSState()

    data = doc.get("fsrs") or {}
    return FSRSState(
        state=data.get("state", "new"),
        difficulty=float(data.get("difficulty", 5.0)),
        stability=float(data.get("stability", 0.0)),
        retrievability=float(data.get("retrievability", 0.0)),
        reps=int(data.get("reps", 0)),
        lapses=int(data.get("lapses", 0)),
        scheduled_days=int(data.get("scheduled_days", 0)),
        elapsed_days=int(data.get("elapsed_days", 0)),
        last_review_at=data.get("last_review_at"),
        due_at=data.get("due_at"),
    )


def _state_to_payload(state: FSRSState) -> dict:
    """Chuyển FSRSState thành payload lưu MongoDB."""
    return {
        "state": state.state,
        "difficulty": state.difficulty,
        "stability": state.stability,
        "retrievability": state.retrievability,
        "reps": state.reps,
        "lapses": state.lapses,
        "scheduled_days": state.scheduled_days,
        "elapsed_days": state.elapsed_days,
        "last_review_at": state.last_review_at,
        "due_at": state.due_at,
    }


def _schedule_from_state(
    user_id: Any,
    course_id: Any,
    topic_id: Any,
    state: FSRSState,
) -> FSRSTopicSchedule:
    """Tạo schema response từ FSRSState."""
    return FSRSTopicSchedule(
        user_id=to_public_id(user_id),
        course_id=to_public_id(course_id),
        topic_id=to_public_id(topic_id),
        state=state.state,
        difficulty=state.difficulty,
        stability=state.stability,
        retrievability=state.retrievability,
        reps=state.reps,
        lapses=state.lapses,
        scheduled_days=state.scheduled_days,
        elapsed_days=state.elapsed_days,
        last_review_at=state.last_review_at,
        due_at=state.due_at,
    )


def _now_utc() -> datetime:
    """Trả thời điểm hiện tại theo UTC."""
    return datetime.now(timezone.utc)

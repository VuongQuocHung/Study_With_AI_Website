"""Tests cho FSRS mới."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone

import src.modules.fsrs.service as fsrs_service
from src.modules.fsrs.models import FSRSState, Rating
from src.modules.fsrs.scheduler import FSRSScheduler
from src.modules.fsrs.service import FSRSService


def test_new_topic_first_good_review_schedules_future_review():
    """Review đầu tiên với rating good phải tạo lịch ôn tiếp theo."""
    scheduler = FSRSScheduler()
    reviewed_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    state = scheduler.review(FSRSState(), Rating.GOOD, reviewed_at)

    assert state.state == "review"
    assert state.reps == 1
    assert state.stability > 0
    assert state.due_at is not None
    assert state.due_at > reviewed_at


def test_again_rating_causes_relearning_and_short_due_time():
    """Rating again phải chuyển sang relearning và hẹn ôn rất gần."""
    scheduler = FSRSScheduler()
    first_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    second_time = first_time + timedelta(days=1)

    state = scheduler.review(FSRSState(), Rating.GOOD, first_time)
    state = scheduler.review(state, Rating.AGAIN, second_time)

    assert state.state == "relearning"
    assert state.lapses == 1
    assert state.scheduled_days == 0
    assert state.due_at == second_time + timedelta(minutes=30)


def test_easy_rating_has_longer_or_equal_interval_than_good():
    """Rating easy nên cho interval dài hơn hoặc bằng good ở lần đầu."""
    scheduler = FSRSScheduler()
    reviewed_at = datetime(2026, 1, 1, tzinfo=timezone.utc)

    good = scheduler.review(FSRSState(), Rating.GOOD, reviewed_at)
    easy = scheduler.review(FSRSState(), Rating.EASY, reviewed_at)

    assert easy.scheduled_days >= good.scheduled_days


def test_retrievability_decreases_over_time():
    """Retrievability phải giảm khi elapsed_days tăng."""
    scheduler = FSRSScheduler()

    r1 = scheduler.retrievability(stability=10.0, elapsed_days=1)
    r2 = scheduler.retrievability(stability=10.0, elapsed_days=30)

    assert r1 > r2


def test_init_from_bkt_weak_due_now_average_due_in_hours():
    """Init từ BKT phải đưa weak/average vào lịch ôn gần."""
    scheduler = FSRSScheduler()
    now = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)

    weak = scheduler.init_from_mastery(FSRSState(), "weak", now)
    average = scheduler.init_from_mastery(FSRSState(), "average", now)

    assert weak.due_at == now
    assert average.due_at == now + timedelta(hours=4)


class FakeFSRSRepository:
    """Fake repository đủ nhỏ để test planner không cần MongoDB."""

    def __init__(self, docs: list[dict]) -> None:
        self.docs = deepcopy(docs)
        self.sessions: list[dict] = []
        self.fsrs_updates: list[dict] = []

    def find_study_session(self, *, user_id, course_id, date, mode):
        for session in reversed(self.sessions):
            if (
                session["user_id"] == user_id
                and session["course_id"] == course_id
                and session["date"] == date
                and session["mode"] == mode
                and session["status"] in {"active", "completed"}
            ):
                return deepcopy(session)
        return None

    def find_session_candidates(self, *, user_id, course_id=None):
        candidates = []
        for doc in self.docs:
            if doc["user_id"] != user_id:
                continue
            if course_id is not None and doc["course_id"] != course_id:
                continue
            if (doc.get("bkt") or {}).get("mastery_level") in {
                "weak",
                "average",
                "good",
                "very_good",
                "excellent",
            }:
                candidates.append(deepcopy(doc))
        return candidates

    def create_study_session(self, payload):
        session = deepcopy(payload)
        session["_id"] = f"session-{len(self.sessions) + 1}"
        self.sessions.append(session)
        return deepcopy(session)

    def get_study_session(self, session_id):
        for session in self.sessions:
            if session["_id"] == session_id:
                return deepcopy(session)
        return None

    def update_study_session(self, session_id, payload):
        for index, session in enumerate(self.sessions):
            if session["_id"] == session_id:
                self.sessions[index] = {**session, **deepcopy(payload)}
                return deepcopy(self.sessions[index])
        return None

    def get_topic_completion_counts_for_date(self, *, user_id, date):
        return {
            topic_id: stats["count"]
            for topic_id, stats in self.get_topic_completion_stats_for_date(
                user_id=user_id,
                date=date,
            ).items()
        }

    def get_topic_completion_stats_for_date(self, *, user_id, date):
        counts: dict[str, int] = {}
        last_completed: dict[str, datetime | None] = {}
        for session in self.sessions:
            if session["user_id"] != user_id or session["date"] != date:
                continue
            for item in session.get("items", []):
                if item.get("status") != "completed":
                    continue
                topic_id = item.get("topic_id")
                counts[topic_id] = counts.get(topic_id, 0) + 1
                completed_at = item.get("completed_at")
                if completed_at and (
                    last_completed.get(topic_id) is None
                    or completed_at > last_completed[topic_id]
                ):
                    last_completed[topic_id] = completed_at
        return {
            topic_id: {
                "count": count,
                "last_completed_at": last_completed.get(topic_id),
            }
            for topic_id, count in counts.items()
        }

    def count_topic_completions_for_date(self, *, user_id, topic_id, date):
        return self.get_topic_completion_counts_for_date(
            user_id=user_id,
            date=date,
        ).get(topic_id, 0)

    def get_course_info(self, course_id):
        return {"name": f"Course {course_id}", "icon": "📘", "color": "primary"}

    def get_topic_name(self, topic_id):
        return f"Topic {topic_id}"

    def get_user_topic_state(self, *, user_id, course_id, topic_id):
        for doc in self.docs:
            if (
                doc["user_id"] == user_id
                and doc["course_id"] == course_id
                and doc["topic_id"] == topic_id
            ):
                return deepcopy(doc)
        return None

    def upsert_fsrs_state(self, *, user_id, course_id, topic_id, fsrs_payload, updated_at):
        self.fsrs_updates.append(
            {
                "user_id": user_id,
                "course_id": course_id,
                "topic_id": topic_id,
                "fsrs": deepcopy(fsrs_payload),
                "updated_at": updated_at,
            }
        )


def _topic_doc(
    topic_id: str,
    *,
    p_know: float,
    mastery_level: str,
    due_at: datetime | None,
    updated_at: datetime | None = None,
) -> dict:
    return {
        "user_id": "student-1",
        "course_id": "course-1",
        "topic_id": topic_id,
        "bkt": {"p_know": p_know, "mastery_level": mastery_level},
        "fsrs": {
            "state": "learning",
            "difficulty": 6.0,
            "stability": 0.5,
            "retrievability": 0.0,
            "reps": 0,
            "lapses": 0,
            "scheduled_days": 0,
            "elapsed_days": 0,
            "last_review_at": None,
            "due_at": due_at,
        },
        "updated_at": updated_at,
    }


def test_study_session_limits_available_topics_and_keeps_locked_preview():
    """Nhóm primary không vượt daily_limit; topic chưa tới hạn chỉ lấp slot còn trống."""
    now = datetime.now(timezone.utc)
    docs = [
        _topic_doc(f"weak-{i}", p_know=0.05 + i * 0.01, mastery_level="weak", due_at=now)
        for i in range(2)
    ]
    docs.extend(
        _topic_doc(
            f"future-{i}",
            p_know=0.3 + i * 0.05,
            mastery_level="good",
            due_at=now + timedelta(days=i + 1),
        )
        for i in range(3)
    )
    service = FSRSService(repository=FakeFSRSRepository(docs))

    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=3,
        preview_limit=2,
    )

    assert session.total_backlog == 5
    assert session.available_count == 2
    assert session.locked_count == 1
    assert len(session.items) == 3
    assert [item.topic_id for item in session.items[:2]] == ["weak-0", "weak-1"]
    assert session.items[2].status == "locked"
    assert not session.items[2].is_available


def test_study_session_default_limits_are_15_primary_and_5_optional():
    """Mặc định: 15 slot chính + 5 slot phụ cho topic đã thành thạo."""
    now = datetime.now(timezone.utc)
    docs = [
        _topic_doc(f"weak-{i}", p_know=0.05 + i * 0.001, mastery_level="weak", due_at=now)
        for i in range(20)
    ]
    docs.extend(
        _topic_doc(
            f"future-{i}",
            p_know=0.3 + i * 0.001,
            mastery_level="good",
            due_at=now + timedelta(days=1),
        )
        for i in range(20)
    )
    docs.extend(
        _topic_doc(
            f"excellent-{i}",
            p_know=0.95 - i * 0.001,
            mastery_level="excellent",
            due_at=None,
        )
        for i in range(7)
    )
    service = FSRSService(repository=FakeFSRSRepository(docs))

    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
    )

    assert session.daily_limit == 15
    assert session.preview_limit == 15
    assert session.optional_limit == 5
    assert session.available_count == 15
    assert session.locked_count == 5
    assert len(session.items) == 20
    assert sum(1 for item in session.items if item.is_required) == 15
    assert sum(1 for item in session.items if item.is_optional) == 5
    assert all(item.reason == "optional_waiting" for item in session.items if item.is_optional)


def test_existing_study_session_replans_when_bkt_state_is_newer(monkeypatch):
    """Session đã materialize phải refresh P(L) khi BKT cập nhật user_topic_states."""
    now = datetime(2026, 7, 10, 5, 40, tzinfo=timezone.utc)
    clock = {"now": now}
    docs = [
        _topic_doc(
            "designpatterns",
            p_know=0.12,
            mastery_level="weak",
            due_at=now,
            updated_at=now - timedelta(minutes=10),
        )
    ]
    repository = FakeFSRSRepository(docs)
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: clock["now"])

    first = service.get_or_create_study_session(user_id="student-1", course_id="course-1")
    assert first.items[0].topic_id == "designpatterns"
    assert first.items[0].p_mastery == 0.12

    completed = service.complete_study_session_item(
        session_id=first.session_id,
        topic_id="designpatterns",
        reviewed_at=now,
    )
    assert completed.items[0].status == "completed"

    repository.docs[0]["bkt"] = {
        "p_know": 0.999779,
        "mastery_level": "excellent",
    }
    repository.docs[0]["updated_at"] = now + timedelta(minutes=1)
    repository.docs.extend(
        _topic_doc(
            f"other-excellent-{i}",
            p_know=0.95 - i * 0.001,
            mastery_level="excellent",
            due_at=None,
            updated_at=now + timedelta(minutes=1),
        )
        for i in range(6)
    )
    clock["now"] = now + timedelta(minutes=2)

    refreshed = service.get_or_create_study_session(user_id="student-1", course_id="course-1")

    item = next(item for item in refreshed.items if item.topic_id == "designpatterns")
    assert item.p_mastery == 0.9998
    assert item.mastery_level == "excellent"
    assert item.status == "completed"
    assert refreshed.generated_at == clock["now"]


def test_replan_keeps_completed_topic_without_exceeding_daily_limit(monkeypatch):
    """Replan after a quiz must not replace the completed topic with a 16th daily topic."""
    now = datetime(2026, 7, 10, 5, 40, tzinfo=timezone.utc)
    clock = {"now": now}
    docs = [
        _topic_doc(
            f"weak-{i}",
            p_know=0.05 + i * 0.001,
            mastery_level="weak",
            due_at=now,
            updated_at=now - timedelta(minutes=10),
        )
        for i in range(16)
    ]
    repository = FakeFSRSRepository(docs)
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: clock["now"])

    first = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=15,
        preview_limit=0,
        optional_limit=0,
    )
    assert len(first.items) == 15
    assert first.items[0].topic_id == "weak-0"

    completed = service.complete_study_session_item(
        session_id=first.session_id,
        topic_id="weak-0",
        reviewed_at=now,
    )
    assert next(item for item in completed.items if item.topic_id == "weak-0").status == "completed"

    repository.docs[0]["fsrs"]["due_at"] = now + timedelta(days=3)
    repository.docs[0]["updated_at"] = now + timedelta(minutes=1)
    clock["now"] = now + timedelta(minutes=2)

    refreshed = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=15,
        preview_limit=0,
        optional_limit=0,
    )

    topic_ids = [item.topic_id for item in refreshed.items]
    assert len(refreshed.items) == 15
    assert "weak-0" in topic_ids
    assert "weak-15" not in topic_ids
    assert next(item for item in refreshed.items if item.topic_id == "weak-0").status == "completed"


def test_mastered_optional_topics_unlock_after_required_round(monkeypatch):
    """Topic mastered nằm ở slot phụ và chỉ mở sau khi xong các slot chính."""
    now = datetime(2026, 1, 4, 9, tzinfo=timezone.utc)
    docs = [
        _topic_doc(f"weak-{i}", p_know=0.05 + i * 0.001, mastery_level="weak", due_at=now)
        for i in range(15)
    ]
    docs.extend(
        _topic_doc(
            f"excellent-{i}",
            p_know=0.95 - i * 0.001,
            mastery_level="excellent",
            due_at=None,
        )
        for i in range(5)
    )
    repository = FakeFSRSRepository(docs)
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: now)

    session = service.get_or_create_study_session(user_id="student-1", course_id="course-1")

    optional_items = [item for item in session.items if item.is_optional]
    assert len(optional_items) == 5
    assert all(item.status == "locked" for item in optional_items)
    assert session.available_count == 15

    updated = session
    for item in [item for item in session.items if item.is_required]:
        updated = service.complete_study_session_item(
            session_id=session.session_id,
            topic_id=item.topic_id,
            reviewed_at=now,
        )

    optional_items = [item for item in updated.items if item.is_optional]
    assert updated.status == "active"
    assert updated.completed_count == 15
    assert updated.available_count == 5
    assert updated.locked_count == 0
    assert all(item.status == "pending" and item.is_available for item in optional_items)
    assert all(item.reason == "optional" for item in optional_items)


def test_existing_study_session_is_replanned_when_default_limits_increase():
    """Session 10/10 đã materialize trong ngày được nâng lên limit mới."""
    now = datetime.now(timezone.utc)
    docs = [
        _topic_doc(f"weak-{i}", p_know=0.05 + i * 0.001, mastery_level="weak", due_at=now)
        for i in range(20)
    ]
    docs.extend(
        _topic_doc(
            f"future-{i}",
            p_know=0.3 + i * 0.001,
            mastery_level="good",
            due_at=now + timedelta(days=1),
        )
        for i in range(20)
    )
    repository = FakeFSRSRepository(docs)
    service = FSRSService(repository=repository)

    old = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=10,
        preview_limit=10,
    )
    upgraded = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
    )

    assert old.session_id == upgraded.session_id
    assert upgraded.daily_limit == 15
    assert upgraded.preview_limit == 15
    assert upgraded.optional_limit == 5
    assert upgraded.available_count == 15
    assert upgraded.locked_count == 0
    assert len(upgraded.items) == 15
    assert len(repository.sessions) == 1


def test_missed_day_creates_new_session_without_rewriting_due_at(monkeypatch):
    """Nếu hôm qua không học, hôm nay tạo session mới và giữ due_at cũ."""
    due_at = datetime(2026, 1, 1, 8, tzinfo=timezone.utc)
    yesterday = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
    today = datetime(2026, 1, 2, 9, tzinfo=timezone.utc)
    docs = [
        _topic_doc(f"overdue-{i}", p_know=0.05 + i * 0.001, mastery_level="weak", due_at=due_at)
        for i in range(20)
    ]
    repository = FakeFSRSRepository(docs)
    service = FSRSService(repository=repository)

    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: yesterday)
    first = service.get_or_create_study_session(user_id="student-1", course_id="course-1")

    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: today)
    second = service.get_or_create_study_session(user_id="student-1", course_id="course-1")

    assert first.session_id != second.session_id
    assert first.date == "2026-01-01"
    assert second.date == "2026-01-02"
    assert second.available_count == 15
    assert len(second.items) == 15
    assert all(item.due_at == due_at for item in second.items)
    assert len(repository.sessions) == 2


def test_study_session_reuses_existing_session_for_same_day():
    """Mở app nhiều lần trong ngày không tạo duplicate session."""
    now = datetime.now(timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-1", p_know=0.1, mastery_level="weak", due_at=now),
    ])
    service = FSRSService(repository=repository)

    first = service.get_or_create_study_session(user_id="student-1", course_id="course-1")
    second = service.get_or_create_study_session(user_id="student-1", course_id="course-1")

    assert first.session_id == second.session_id
    assert len(repository.sessions) == 1


def test_complete_locked_session_item_is_rejected():
    """Backend phải chặn topic chưa tới hạn, không chỉ dựa vào UI."""
    now = datetime.now(timezone.utc)
    service = FSRSService(repository=FakeFSRSRepository([
        _topic_doc("weak-1", p_know=0.1, mastery_level="weak", due_at=now),
        _topic_doc(
            "future-1",
            p_know=0.3,
            mastery_level="good",
            due_at=now + timedelta(days=1),
        ),
    ]))
    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=2,
        preview_limit=1,
    )

    locked_item = next(item for item in session.items if item.status == "locked")

    try:
        service.complete_study_session_item(
            session_id=session.session_id,
            topic_id=locked_item.topic_id,
            rating=Rating.GOOD,
        )
    except PermissionError as exc:
        assert "chưa tới hạn" in str(exc)
    else:
        raise AssertionError("Expected PermissionError for locked item")


def test_complete_available_session_item_can_update_fsrs():
    """Complete item available với rating sẽ gọi review_topic và ghi FSRS mới."""
    now = datetime.now(timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-1", p_know=0.1, mastery_level="weak", due_at=now),
    ])
    service = FSRSService(repository=repository)
    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=1,
        preview_limit=0,
    )

    updated = service.complete_study_session_item(
        session_id=session.session_id,
        topic_id="weak-1",
        rating=Rating.GOOD,
        reviewed_at=now,
    )

    assert updated.completed_count == 1
    assert updated.status == "completed"
    assert repository.fsrs_updates
    assert repository.fsrs_updates[0]["topic_id"] == "weak-1"


def test_completing_session_item_twice_does_not_review_fsrs_twice():
    """Complete item phải idempotent để không schedule cùng topic lặp ngay."""
    now = datetime.now(timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-1", p_know=0.1, mastery_level="weak", due_at=now),
    ])
    service = FSRSService(repository=repository)
    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=1,
        preview_limit=0,
    )

    service.complete_study_session_item(
        session_id=session.session_id,
        topic_id="weak-1",
        rating=Rating.AGAIN,
        reviewed_at=now,
    )
    service.complete_study_session_item(
        session_id=session.session_id,
        topic_id="weak-1",
        rating=Rating.AGAIN,
        reviewed_at=now + timedelta(minutes=1),
    )

    assert len(repository.fsrs_updates) == 1


def test_topic_reaching_daily_attempt_limit_is_not_planned_again(monkeypatch):
    """Topic đã completed 5 lần trong ngày không được đưa vào session mới."""
    now = datetime(2026, 1, 3, 9, tzinfo=timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-limited", p_know=0.1, mastery_level="weak", due_at=now),
        _topic_doc("weak-open", p_know=0.2, mastery_level="weak", due_at=now),
    ])
    for index in range(5):
        repository.sessions.append({
            "_id": f"done-{index}",
            "user_id": "student-1",
            "course_id": "course-1",
            "date": "2026-01-03",
            "mode": "topic_retry",
            "status": "completed",
            "items": [{
                "topic_id": "weak-limited",
                "status": "completed",
                "is_available": True,
            }],
        })
    service = FSRSService(repository=repository)

    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: now)
    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=15,
        preview_limit=0,
    )

    assert [item.topic_id for item in session.items] == ["weak-open"]


def test_existing_session_replans_when_topic_reaches_daily_attempt_limit(monkeypatch):
    """Session cũ được replan nếu một topic pending đã đạt quota trong ngày."""
    now = datetime(2026, 1, 3, 9, tzinfo=timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-limited", p_know=0.1, mastery_level="weak", due_at=now),
        _topic_doc("weak-open", p_know=0.2, mastery_level="weak", due_at=now),
    ])
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: now)
    first = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=2,
        preview_limit=0,
    )
    assert [item.topic_id for item in first.items] == ["weak-limited", "weak-open"]

    for index in range(5):
        repository.sessions.append({
            "_id": f"done-{index}",
            "user_id": "student-1",
            "course_id": "course-1",
            "date": "2026-01-03",
            "mode": "topic_retry",
            "status": "completed",
            "items": [{
                "topic_id": "weak-limited",
                "status": "completed",
                "is_available": True,
            }],
        })

    replanned = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=2,
        preview_limit=0,
    )

    assert replanned.session_id == first.session_id
    assert [item.topic_id for item in replanned.items] == ["weak-open"]


def test_topic_in_cooldown_is_planned_as_locked(monkeypatch):
    """Topic vừa ôn trong vòng cooldown được preview locked thay vì làm ngay."""
    last_completed = datetime(2026, 1, 3, 9, tzinfo=timezone.utc)
    now = last_completed + timedelta(minutes=15)
    repository = FakeFSRSRepository([
        _topic_doc("weak-cooling", p_know=0.1, mastery_level="weak", due_at=last_completed),
    ])
    repository.sessions.append({
        "_id": "done-1",
        "user_id": "student-1",
        "course_id": "course-1",
        "date": "2026-01-03",
        "mode": "topic_retry",
        "status": "completed",
        "items": [{
            "topic_id": "weak-cooling",
            "status": "completed",
            "is_available": True,
            "completed_at": last_completed,
        }],
    })
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: now)

    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=1,
        preview_limit=1,
    )

    assert session.available_count == 0
    assert session.locked_count == 1
    assert session.items[0].topic_id == "weak-cooling"
    assert session.items[0].reason == "cooldown"
    assert session.items[0].locked_until == last_completed + timedelta(minutes=30)
    assert not session.items[0].is_available


def test_complete_session_item_rejects_review_before_cooldown_gap(monkeypatch):
    """Backend chặn ôn lại cùng topic nếu chưa hết cooldown."""
    now = datetime(2026, 1, 3, 9, tzinfo=timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-1", p_know=0.1, mastery_level="weak", due_at=now),
    ])
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: now)
    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=1,
        preview_limit=0,
    )
    repository.sessions.append({
        "_id": "done-1",
        "user_id": "student-1",
        "course_id": "course-1",
        "date": "2026-01-03",
        "mode": "topic_retry",
        "status": "completed",
        "items": [{
            "topic_id": "weak-1",
            "status": "completed",
            "is_available": True,
            "completed_at": now - timedelta(minutes=15),
        }],
    })

    try:
        service.complete_study_session_item(
            session_id=session.session_id,
            topic_id="weak-1",
            rating=Rating.AGAIN,
            reviewed_at=now,
        )
    except PermissionError as exc:
        assert "30 phút" in str(exc)
    else:
        raise AssertionError("Expected PermissionError for cooldown")

    assert repository.fsrs_updates == []


def test_complete_session_item_rejects_sixth_attempt_in_same_day(monkeypatch):
    """Backend chặn lượt ôn thứ 6 của cùng topic trong một ngày."""
    now = datetime(2026, 1, 3, 9, tzinfo=timezone.utc)
    repository = FakeFSRSRepository([
        _topic_doc("weak-1", p_know=0.1, mastery_level="weak", due_at=now),
    ])
    service = FSRSService(repository=repository)
    monkeypatch.setattr(fsrs_service, "_now_utc", lambda: now)
    session = service.get_or_create_study_session(
        user_id="student-1",
        course_id="course-1",
        daily_limit=1,
        preview_limit=0,
    )
    for index in range(5):
        repository.sessions.append({
            "_id": f"done-{index}",
            "user_id": "student-1",
            "course_id": "course-1",
            "date": "2026-01-03",
            "mode": "topic_retry",
            "status": "completed",
            "items": [{
                "topic_id": "weak-1",
                "status": "completed",
                "is_available": True,
            }],
        })

    try:
        service.complete_study_session_item(
            session_id=session.session_id,
            topic_id="weak-1",
            rating=Rating.AGAIN,
            reviewed_at=now,
        )
    except PermissionError as exc:
        assert "giới hạn 5 lần" in str(exc)
    else:
        raise AssertionError("Expected PermissionError for sixth daily attempt")

    assert repository.fsrs_updates == []

"""Tests cho FSRS mới."""

from datetime import datetime, timedelta, timezone

from src.modules.fsrs.models import FSRSState, Rating
from src.modules.fsrs.scheduler import FSRSScheduler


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

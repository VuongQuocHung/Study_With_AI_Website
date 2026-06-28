"""Thuật toán FSRS đơn giản cho việc lập lịch ôn tập theo topic.

Module này chỉ chứa công thức và rule cập nhật state. Nó không đọc/ghi DB.
Mục tiêu là dễ hiểu, dễ chỉnh tham số, và phù hợp với schema
`user_topic_states.fsrs` hiện tại.
"""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from src.core.config import settings
from src.modules.fsrs.models import FSRSState, Rating


class FSRSScheduler:
    """Bộ lập lịch FSRS cho một topic của một sinh viên."""

    def __init__(
        self,
        request_retention: float | None = None,
        max_interval_days: int | None = None,
    ) -> None:
        self.request_retention = request_retention or settings.FSRS_REQUEST_RETENTION
        self.max_interval_days = max_interval_days or settings.FSRS_MAX_INTERVAL_DAYS

    def review(
        self,
        current: FSRSState | None,
        rating: Rating,
        reviewed_at: datetime | None = None,
    ) -> FSRSState:
        """Cập nhật FSRS sau một lần sinh viên ôn topic.

        Args:
            current: State FSRS hiện tại. Nếu None, coi như topic mới.
            rating: Chất lượng nhớ của sinh viên: again/hard/good/easy.
            reviewed_at: Thời điểm ôn. Nếu None, dùng hiện tại UTC.

        Returns:
            State FSRS mới, đã có `due_at` cho lần ôn tiếp theo.
        """
        now = _ensure_utc(reviewed_at)
        state = current or FSRSState()
        elapsed_days = _elapsed_days(state.last_review_at, now)
        retrievability = self.retrievability(state.stability, elapsed_days)

        if state.reps == 0 or state.state == "new" or state.stability <= 0:
            difficulty = self._initial_difficulty(rating)
            stability = self._initial_stability(rating)
        else:
            difficulty = self._next_difficulty(state.difficulty, rating)
            stability = self._next_stability(
                stability=state.stability,
                difficulty=difficulty,
                retrievability=retrievability,
                rating=rating,
            )

        scheduled_days, due_at, next_state = self._schedule_next(
            rating=rating,
            stability=stability,
            reviewed_at=now,
            was_new=state.reps == 0,
        )

        return FSRSState(
            state=next_state,
            difficulty=round(difficulty, 4),
            stability=round(stability, 4),
            retrievability=round(retrievability, 4),
            reps=state.reps + 1,
            lapses=state.lapses + (1 if rating == Rating.AGAIN else 0),
            scheduled_days=scheduled_days,
            elapsed_days=elapsed_days,
            last_review_at=now,
            due_at=due_at,
        )

    def init_from_mastery(
        self,
        current: FSRSState | None,
        mastery_level: str,
        now: datetime | None = None,
    ) -> FSRSState:
        """Khởi tạo lịch ôn ban đầu từ kết quả BKT.

        Đây không phải một review thật. Hàm chỉ dùng `mastery_level` để đưa
        topic vào hàng đợi ôn gần hay xa:
        - weak: ôn ngay
        - average: ôn sau vài giờ
        - good: ôn ngày mai
        - very_good/excellent: optional, không ép lịch
        """
        now = _ensure_utc(now)
        state = current or FSRSState()

        if mastery_level == "weak":
            return _replace_schedule(
                state,
                state_name="learning",
                difficulty=7.0,
                stability=0.1,
                scheduled_days=0,
                due_at=now,
            )
        if mastery_level == "average":
            return _replace_schedule(
                state,
                state_name="learning",
                difficulty=6.0,
                stability=0.5,
                scheduled_days=0,
                due_at=now + timedelta(hours=settings.FSRS_AVERAGE_INIT_DELAY_HOURS),
            )
        if mastery_level == "good":
            return _replace_schedule(
                state,
                state_name="review",
                difficulty=5.0,
                stability=1.5,
                scheduled_days=1,
                due_at=now + timedelta(days=1),
            )

        return _replace_schedule(
            state,
            state_name="new",
            difficulty=state.difficulty,
            stability=state.stability,
            scheduled_days=0,
            due_at=None,
        )

    @staticmethod
    def retrievability(stability: float, elapsed_days: int) -> float:
        """Tính xác suất còn nhớ tại thời điểm hiện tại.

        Stability càng cao thì đường quên càng chậm. Khi chưa có stability,
        retrievability được xem là 0.
        """
        if stability <= 0:
            return 0.0
        return max(0.0, min(1.0, (1 + elapsed_days / (9 * stability)) ** -1))

    @staticmethod
    def _initial_difficulty(rating: Rating) -> float:
        """Độ khó ban đầu: nhớ càng dễ thì difficulty càng thấp."""
        return _clamp(5.0 + (3 - rating.value_int) * 0.8, 1.0, 10.0)

    @staticmethod
    def _initial_stability(rating: Rating) -> float:
        """Độ bền trí nhớ ban đầu theo rating đầu tiên."""
        return {
            Rating.AGAIN: 0.1,
            Rating.HARD: 1.0,
            Rating.GOOD: 2.5,
            Rating.EASY: 4.0,
        }[rating]

    @staticmethod
    def _next_difficulty(difficulty: float, rating: Rating) -> float:
        """Cập nhật difficulty sau review.

        Rating thấp làm topic khó hơn; rating easy làm topic dễ hơn một chút.
        """
        next_difficulty = difficulty + (3 - rating.value_int) * 0.35
        return _clamp(next_difficulty, 1.0, 10.0)

    @staticmethod
    def _next_stability(
        *,
        stability: float,
        difficulty: float,
        retrievability: float,
        rating: Rating,
    ) -> float:
        """Cập nhật stability sau review."""
        if rating == Rating.AGAIN:
            forgetting_penalty = 0.45 + 0.25 * (1 - retrievability)
            return max(0.1, stability * forgetting_penalty)

        rating_growth = {
            Rating.HARD: 0.15,
            Rating.GOOD: 0.55,
            Rating.EASY: 1.0,
        }[rating]
        difficulty_factor = (11 - difficulty) / 10
        recall_gap = max(0.05, 1 - retrievability)
        next_stability = stability * (1 + rating_growth * difficulty_factor * (1 + recall_gap))
        return max(0.1, next_stability)

    def _next_interval(self, stability: float) -> int:
        """Tính số ngày tới lần ôn kế tiếp theo target retention."""
        interval = 9 * stability * (1 / self.request_retention - 1)
        return max(1, min(self.max_interval_days, round(interval)))

    def _schedule_next(
        self,
        *,
        rating: Rating,
        stability: float,
        reviewed_at: datetime,
        was_new: bool,
    ) -> tuple[int, datetime, str]:
        """Tính due_at và state kế tiếp."""
        if rating == Rating.AGAIN:
            return 0, reviewed_at + timedelta(minutes=30), "relearning"

        interval = self._next_interval(stability)
        next_state = "learning" if was_new and rating == Rating.HARD else "review"
        return interval, reviewed_at + timedelta(days=interval), next_state


def _ensure_utc(value: datetime | None) -> datetime:
    """Chuẩn hóa datetime về timezone UTC."""
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _elapsed_days(last_review_at: datetime | None, now: datetime) -> int:
    """Tính số ngày từ lần ôn trước đến hiện tại."""
    if last_review_at is None:
        return 0
    last = _ensure_utc(last_review_at)
    return max(0, math.floor((now - last).total_seconds() / 86400))


def _clamp(value: float, min_value: float, max_value: float) -> float:
    """Giới hạn value trong khoảng [min_value, max_value]."""
    return max(min_value, min(max_value, value))


def _replace_schedule(
    state: FSRSState,
    *,
    state_name: str,
    difficulty: float,
    stability: float,
    scheduled_days: int,
    due_at: datetime | None,
) -> FSRSState:
    """Tạo state mới khi chỉ muốn thay phần lịch từ BKT."""
    return FSRSState(
        state=state_name,  # type: ignore[arg-type]
        difficulty=round(difficulty, 4),
        stability=round(stability, 4),
        retrievability=state.retrievability,
        reps=state.reps,
        lapses=state.lapses,
        scheduled_days=scheduled_days,
        elapsed_days=state.elapsed_days,
        last_review_at=state.last_review_at,
        due_at=due_at,
    )

"""BKT → FSRS Bridge — biến kết quả BKT thành lộ trình ôn tập.

Thiết kế (xem docs/bkt-fsrs-pipeline.md để biết đầy đủ luồng + ví dụ):

    BKT phân loại mỗi topic theo P(L) thành 4 mức: Yếu, Trung bình, Tốt,
    Thành thạo (xem bkt/tracker.py: learning_action_for_mastery). Hai nhóm
    được xử lý khác nhau:

    - Yếu / Trung bình (REVIEW_FOUNDATION / REINFORCE): còn chưa chắc, cần
      một lịch ôn cụ thể → đẩy qua FSRSScheduler để tính next_review,
      stability, difficulty như một lượt review thật (rating Again/Hard).
      Việc này chỉ nên gọi tại thời điểm BKT vừa cập nhật (ngay sau khi
      sinh viên nộp bài), không gọi lại mỗi lần xem dashboard — nếu không
      sẽ tính "review" giả mỗi lần load trang, làm sai lệch stability.

    - Tốt / Thành thạo (ADVANCE / CHALLENGE): không tạo/cập nhật FSRS Card.
      Chỉ liệt kê như gợi ý "ôn thêm nếu muốn", không có lịch ép buộc.
      Để tránh trường hợp một topic "Thành thạo" rồi bị bỏ quên vĩnh viễn
      (BKT không tự suy giảm P(L) theo thời gian), mỗi topic trong nhóm này
      được đánh dấu `is_stale=True` nếu `last_reviewed_at` đã quá
      `DEFAULT_STALE_AFTER_DAYS` ngày — một rule kiểm tra ngày thuần túy,
      không cần FSRS.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, Iterable, Optional

from src.core.schemas import (
    OptionalReviewItem,
    ScheduledReviewItem,
    StudyPlanResponse,
)
from src.modules.bkt.tracker import (
    ADVANCE,
    CHALLENGE,
    REINFORCE,
    REVIEW_FOUNDATION,
    StudentTracker,
    _subject_matches,
    get_topic_subject,
    learning_action_for_mastery,
)
from src.modules.fsrs.models import Card
from src.modules.fsrs.scheduler import FSRSScheduler

# Topic chưa ôn quá lâu (dù P(L) cao) vẫn được nhắc lại trong danh sách optional.
DEFAULT_STALE_AFTER_DAYS = 60

# Map learning_action (BKT) → rating FSRS (1=Again, 2=Hard) — chỉ áp dụng
# cho 2 nhóm cần lịch ôn cụ thể. Tốt/Thành thạo không có rating vì không
# đi qua FSRS (xem module docstring).
_ACTION_TO_RATING: Dict[str, int] = {
    REVIEW_FOUNDATION: 1,
    REINFORCE: 2,
}


def sync_reviewed_skills(
    tracker: StudentTracker,
    cards: Dict[str, Card],
    skill_ids: Iterable[str],
    scheduler: Optional[FSRSScheduler] = None,
    review_date: Optional[datetime] = None,
) -> Dict[str, Card]:
    """Cập nhật FSRS Card cho các skill vừa được BKT ghi nhận quan sát mới.

    Gọi hàm này ngay sau khi `tracker.record_response(...)` chạy xong cho
    một loạt skill (ví dụ ngay sau khi chấm bài đánh giá năng lực hoặc một
    lượt quiz). Chỉ skill rơi vào nhóm Yếu/Trung bình mới được review qua
    FSRS; skill đã Tốt/Thành thạo bị bỏ qua (không tạo Card, không đụng
    Card cũ nếu có) để tránh lập lịch không cần thiết cho kiến thức đã chắc.

    Tham số:
        tracker: StudentTracker đã record_response xong cho các skill này.
        cards: Dict card_id → Card hiện có của sinh viên (lấy từ
            fsrs/registry.get_cards), sẽ được cập nhật in-place và trả về.
        skill_ids: Các skill vừa có quan sát mới cần đồng bộ sang FSRS.
        scheduler: FSRSScheduler dùng để tính lịch. Nếu None, tạo mới.
        review_date: Thời điểm coi là "vừa ôn xong". Nếu None, dùng hiện tại.

    Trả về:
        Dict card_id → Card đã cập nhật, chỉ gồm các skill thực sự được
        đồng bộ qua FSRS trong lần gọi này (Yếu/Trung bình).
    """
    scheduler = scheduler or FSRSScheduler()
    updated: Dict[str, Card] = {}

    for skill_id in skill_ids:
        state = tracker.get_skill(skill_id)
        action = learning_action_for_mastery(state.p_mastery)
        rating = _ACTION_TO_RATING.get(action)
        if rating is None:
            # Tốt/Thành thạo — không đi qua FSRS, giữ nguyên Card cũ (nếu có)
            # từ lúc skill còn yếu, không review thêm.
            continue

        card = cards.get(skill_id) or Card(card_id=skill_id)
        card, _log = scheduler.review(card, rating, review_date)
        cards[skill_id] = card
        updated[skill_id] = card

    return updated


def _scheduled_items(
    tracker: StudentTracker,
    cards: Dict[str, Card],
    subject: Optional[str],
) -> list[ScheduledReviewItem]:
    """Danh sách topic Yếu/Trung bình đang có lịch ôn từ FSRS Card."""
    items = []
    for skill_id, state in tracker._skills.items():
        if subject and not _subject_matches(skill_id, subject):
            continue

        action = learning_action_for_mastery(state.p_mastery)
        if action not in (REVIEW_FOUNDATION, REINFORCE):
            continue

        card = cards.get(skill_id)
        if card is None or card.next_review is None:
            # Skill yếu/trung bình nhưng chưa từng được sync qua FSRS
            # (ví dụ vừa hạ mức nhưng sync_reviewed_skills chưa kịp chạy).
            continue

        model = tracker._models[skill_id]
        items.append(
            ScheduledReviewItem(
                skill_id=skill_id,
                subject=get_topic_subject(skill_id),
                level=model.mastery_level(state),
                p_mastery=round(state.p_mastery, 4),
                next_review=card.next_review,
                interval_days=card.scheduled_days,
                stability=round(card.stability, 3),
                difficulty=round(card.difficulty, 3),
            )
        )

    items.sort(key=lambda item: item.next_review)
    return items


def _optional_items(
    tracker: StudentTracker,
    subject: Optional[str],
    now: datetime,
    stale_after_days: int,
) -> list[OptionalReviewItem]:
    """Danh sách topic Tốt/Thành thạo — gợi ý ôn thêm, đánh dấu stale nếu lâu."""
    items = []
    for skill_id, state in tracker._skills.items():
        if subject and not _subject_matches(skill_id, subject):
            continue

        action = learning_action_for_mastery(state.p_mastery)
        if action not in (ADVANCE, CHALLENGE):
            continue

        model = tracker._models[skill_id]
        last = state.last_reviewed_at
        is_stale = last is None or (now - last).days >= stale_after_days

        items.append(
            OptionalReviewItem(
                skill_id=skill_id,
                subject=get_topic_subject(skill_id),
                level=model.mastery_level(state),
                p_mastery=round(state.p_mastery, 4),
                last_reviewed_at=last,
                is_stale=is_stale,
            )
        )

    # Stale lên trước, trong từng nhóm sắp theo p_mastery tăng dần.
    items.sort(key=lambda item: (not item.is_stale, item.p_mastery))
    return items


def build_study_plan(
    student_id: str,
    tracker: StudentTracker,
    cards: Dict[str, Card],
    subject: Optional[str] = None,
    stale_after_days: int = DEFAULT_STALE_AFTER_DAYS,
    now: Optional[datetime] = None,
) -> StudyPlanResponse:
    """Tổng hợp lộ trình ôn tập đầy đủ: scheduled (FSRS) + optional (BKT).

    Hàm này chỉ ĐỌC trạng thái hiện có (tracker + cards), không gọi
    scheduler.review() — việc tạo/cập nhật lịch phải xảy ra trước đó qua
    `sync_reviewed_skills()` ngay tại thời điểm BKT có quan sát mới. Nhờ
    vậy gọi `build_study_plan` nhiều lần (ví dụ mỗi lần load dashboard)
    không làm sai lệch FSRS Card.

    Tham số:
        student_id: Định danh sinh viên.
        tracker: StudentTracker hiện tại của sinh viên.
        cards: Dict card_id → Card hiện có của sinh viên.
        subject: Tên môn học cần lọc (theo tên đầy đủ, ví dụ "Cơ sở dữ
            liệu"). None nghĩa là lấy tất cả môn.
        stale_after_days: Số ngày không ôn tới mới bị đánh dấu stale.
        now: Thời điểm hiện tại dùng để tính stale. None nghĩa là dùng
            thời điểm gọi hàm.

    Trả về:
        `StudyPlanResponse` gồm danh sách scheduled và optional.
    """
    now = now or datetime.utcnow()

    return StudyPlanResponse(
        student_id=student_id,
        subject=subject,
        scheduled=_scheduled_items(tracker, cards, subject),
        optional=_optional_items(tracker, subject, now, stale_after_days),
        generated_at=now,
    )

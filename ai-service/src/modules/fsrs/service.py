"""Service FSRS thao tác với MongoDB."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from src.core.config import settings
from src.modules.bkt.repository import to_public_id
from src.modules.fsrs.models import FSRSState, Rating
from src.modules.fsrs.repository import FSRSRepository
from src.modules.fsrs.scheduler import FSRSScheduler
from src.modules.fsrs.schemas import (
    FSRSInitFromBKTResponse,
    FSRSTopicSchedule,
    FSRSDueTopicsResponse,
    StudyPlanResponse,
    StudyPlanScheduledItem,
    StudyPlanOptionalItem,
    StudySessionItem,
    StudySessionResponse,
)


SESSION_MODE_DAILY_REVIEW = "daily_review"
ACTIVE_SESSION_STATUSES = {"active", "completed"}
OPTIONAL_MASTERY_LEVELS = {"very_good", "excellent"}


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

    def get_study_plan(self, *, user_id: str) -> StudyPlanResponse:
        """Tạo lộ trình ôn tập từ tất cả user_topic_states của sinh viên.

        - scheduled: topic weak/average/good — cần ôn, có lịch FSRS
        - optional: topic very_good/excellent — đã chắc, ôn thêm nếu muốn
        """
        # Lấy tất cả user_topic_states cho user này (mọi course)
        docs = list(self.repository.collection.find({"user_id": user_id}))
        now = _now_utc()

        # Map mastery_level sang tên tiếng Việt cho frontend
        level_vi = {
            "weak": "Yếu",
            "average": "Trung bình",
            "good": "Tốt",
            "very_good": "Tốt",
            "excellent": "Thành thạo",
        }

        scheduled: list[StudyPlanScheduledItem] = []
        optional: list[StudyPlanOptionalItem] = []

        course_infos = {}
        topic_names = {}

        for doc in docs:
            bkt = doc.get("bkt") or {}
            fsrs = doc.get("fsrs") or {}
            mastery_level = bkt.get("mastery_level", "weak")
            p_know = float(bkt.get("p_know", 0.0))
            topic_id = to_public_id(doc.get("topic_id", ""))
            course_id = to_public_id(doc.get("course_id", ""))
            level_name = level_vi.get(mastery_level, "Yếu")

            if course_id not in course_infos:
                c_info = self.repository.get_course_info(course_id) or {}
                course_infos[course_id] = {
                    "name": c_info.get("name", "Môn học không xác định"),
                    "icon": c_info.get("icon", "📚"),
                    "color": c_info.get("color", "primary"),
                }
            if topic_id not in topic_names:
                topic_names[topic_id] = self.repository.get_topic_name(topic_id) or topic_id

            ci = course_infos[course_id]
            t_name = topic_names[topic_id]

            if mastery_level in {"very_good", "excellent"}:
                # Optional — topic đã chắc
                last_review = fsrs.get("last_review_at")
                last_review_str = last_review.isoformat() if last_review else None
                is_stale = False
                if last_review:
                    try:
                        days_since = (now - last_review).days
                    except Exception:
                        days_since = 0
                    is_stale = days_since > 60

                optional.append(StudyPlanOptionalItem(
                    skill_id=topic_id,
                    skill_name=t_name,
                    subject=course_id,
                    subject_name=ci["name"],
                    subject_icon=ci["icon"],
                    subject_color=ci["color"],
                    level=level_name,
                    p_mastery=round(p_know, 4),
                    last_reviewed_at=last_review_str,
                    is_stale=is_stale,
                ))
            else:
                # Scheduled — topic cần ôn
                due_at = fsrs.get("due_at")
                next_review_str = due_at.isoformat() if due_at else now.isoformat()

                scheduled.append(StudyPlanScheduledItem(
                    skill_id=topic_id,
                    skill_name=t_name,
                    subject=course_id,
                    subject_name=ci["name"],
                    subject_icon=ci["icon"],
                    subject_color=ci["color"],
                    level=level_name,
                    p_mastery=round(p_know, 4),
                    next_review=next_review_str,
                    interval_days=int(fsrs.get("scheduled_days", 0)),
                    stability=float(fsrs.get("stability", 0.0)),
                    difficulty=float(fsrs.get("difficulty", 5.0)),
                ))

        # Sort: scheduled theo p_mastery thấp nhất trước (ưu tiên ôn), optional theo p_mastery cao nhất
        scheduled.sort(key=lambda x: x.p_mastery)
        optional.sort(key=lambda x: -x.p_mastery)

        return StudyPlanResponse(
            student_id=user_id,
            subject=None,
            scheduled=scheduled,
            optional=optional,
            generated_at=now.isoformat(),
        )

    def get_or_create_study_session(
        self,
        *,
        user_id: str,
        course_id: str | None = None,
        daily_limit: int | None = None,
        preview_limit: int | None = None,
        optional_limit: int | None = None,
    ) -> StudySessionResponse:
        """Lấy hoặc tạo phiên ôn tập hằng ngày cho sinh viên.

        Session giữ `daily_limit` slot chính cho topic chưa vững và thêm
        `optional_limit` slot phụ cho topic đã thành thạo.
        """
        now = _now_utc()
        date = now.date().isoformat()
        daily_limit = max(
            0,
            daily_limit
            if daily_limit is not None
            else settings.FSRS_STUDY_SESSION_DAILY_LIMIT,
        )
        preview_limit = max(
            0,
            preview_limit
            if preview_limit is not None
            else settings.FSRS_STUDY_SESSION_PREVIEW_LIMIT,
        )
        optional_limit = max(
            0,
            optional_limit
            if optional_limit is not None
            else settings.FSRS_STUDY_SESSION_OPTIONAL_LIMIT,
        )

        existing = self.repository.find_study_session(
            user_id=user_id,
            course_id=course_id,
            date=date,
            mode=SESSION_MODE_DAILY_REVIEW,
        )
        if existing:
            refreshed = self._refresh_session_availability(existing, now)
            completion_stats = self.repository.get_topic_completion_stats_for_date(
                user_id=user_id,
                date=date,
            )
            candidates: list[dict] | None = None
            if (
                _session_needs_replan(
                    refreshed,
                    daily_limit,
                    preview_limit,
                    optional_limit,
                )
                or _session_has_blocked_topic(refreshed, completion_stats, now)
            ):
                candidates = self.repository.find_session_candidates(
                    user_id=user_id,
                    course_id=course_id,
                )
                refreshed = self._build_session_payload(
                    user_id=user_id,
                    course_id=course_id,
                    date=date,
                    candidates=candidates,
                    now=now,
                    daily_limit=daily_limit,
                    preview_limit=preview_limit,
                    optional_limit=optional_limit,
                    completion_stats=completion_stats,
                    previous_session=refreshed,
                )
                refreshed["_id"] = existing["_id"]

            else:
                candidates = self.repository.find_session_candidates(
                    user_id=user_id,
                    course_id=course_id,
                )
                if _session_is_stale_for_candidates(refreshed, candidates):
                    refreshed = self._build_session_payload(
                        user_id=user_id,
                        course_id=course_id,
                        date=date,
                        candidates=candidates,
                        now=now,
                        daily_limit=daily_limit,
                        preview_limit=preview_limit,
                        optional_limit=optional_limit,
                        completion_stats=completion_stats,
                        previous_session=refreshed,
                    )
                    refreshed["_id"] = existing["_id"]

            if refreshed != existing:
                updated = self.repository.update_study_session(
                    existing["_id"],
                    _session_update_payload(refreshed),
                )
                existing = updated or refreshed
            return _session_response(existing)

        candidates = self.repository.find_session_candidates(
            user_id=user_id,
            course_id=course_id,
        )
        completion_stats = self.repository.get_topic_completion_stats_for_date(
            user_id=user_id,
            date=date,
        )
        payload = self._build_session_payload(
            user_id=user_id,
            course_id=course_id,
            date=date,
            candidates=candidates,
            now=now,
            daily_limit=daily_limit,
            preview_limit=preview_limit,
            optional_limit=optional_limit,
            completion_stats=completion_stats,
        )
        session = self.repository.create_study_session(payload)
        return _session_response(session)

    def complete_study_session_item(
        self,
        *,
        session_id: str,
        topic_id: str,
        rating: Rating | None = None,
        reviewed_at: datetime | None = None,
    ) -> StudySessionResponse:
        """Đánh dấu một topic trong session là hoàn thành.

        Topic bị khóa sẽ bị từ chối ở service, kể cả khi frontend gửi request.
        Nếu có `rating`, đây được xem là một review thật và cập nhật FSRS.
        """
        session = self.repository.get_study_session(session_id)
        if not session:
            raise LookupError("Không tìm thấy study session.")
        if session.get("status") not in ACTIVE_SESSION_STATUSES:
            raise ValueError("Study session không còn hoạt động.")

        now = _now_utc()
        refreshed = self._refresh_session_availability(session, now)
        items = refreshed.get("items") or []
        item = next((i for i in items if i.get("topic_id") == topic_id), None)
        if item is None:
            raise LookupError("Topic không nằm trong study session này.")
        if item.get("status") == "locked" or not item.get("is_available", False):
            raise PermissionError("Topic này chưa tới hạn ôn nên chưa thể làm.")
        if item.get("status") == "completed":
            return _session_response(refreshed)
        completed_at = _ensure_utc(reviewed_at) if reviewed_at else now
        stats = self.repository.get_topic_completion_stats_for_date(
            user_id=refreshed["user_id"],
            date=refreshed.get("date", now.date().isoformat()),
        )
        topic_stats = stats.get(to_public_id(topic_id), {})
        daily_attempts = int(topic_stats.get("count", 0))
        max_daily_attempts = settings.FSRS_TOPIC_DAILY_REVIEW_LIMIT
        if daily_attempts >= max_daily_attempts:
            raise PermissionError(
                f"Topic này đã đạt giới hạn {max_daily_attempts} lần ôn trong ngày."
            )
        cooldown_until = _cooldown_until(topic_stats.get("last_completed_at"))
        if cooldown_until is not None and cooldown_until > completed_at:
            raise PermissionError(
                f"Topic này vừa được ôn; vui lòng chờ đủ {settings.FSRS_TOPIC_REVIEW_COOLDOWN_MINUTES} phút trước khi ôn lại."
            )

        item["status"] = "completed"
        item["completed_at"] = completed_at
        item["daily_attempts"] = daily_attempts + 1
        item["max_daily_attempts"] = max_daily_attempts
        item["cooldown_until"] = _cooldown_until(completed_at)
        if rating is not None:
            item["rating"] = rating.value
            schedule = self.review_topic(
                user_id=to_public_id(refreshed["user_id"]),
                course_id=item["course_id"],
                topic_id=item["topic_id"],
                rating=rating,
                reviewed_at=completed_at,
            )
            item["next_due_at"] = schedule.due_at

        _refresh_items_availability(items, completed_at)
        if _all_available_items_completed(items):
            refreshed["status"] = "completed"
            refreshed["completed_at"] = completed_at
            refreshed["ended_at"] = completed_at
        else:
            refreshed["status"] = "active"

        refreshed["items"] = items
        refreshed["topic_ids_covered"] = [i["topic_id"] for i in items]
        updated = self.repository.update_study_session(
            refreshed["_id"],
            _session_update_payload(refreshed),
        )
        return _session_response(updated or refreshed)

    def _plan_session_items(
        self,
        docs: list[dict],
        *,
        now: datetime,
        daily_limit: int,
        preview_limit: int,
        optional_limit: int,
        completion_stats: dict[str, dict],
    ) -> list[dict]:
        """Chọn topic cho session: primary tối đa 15, optional tối đa 5."""
        course_infos: dict[str, dict] = {}
        topic_names: dict[str, str] = {}
        enriched = [
            _session_candidate_from_doc(
                doc,
                self.repository,
                now,
                course_infos,
                topic_names,
                completion_stats.get(to_public_id(doc.get("topic_id", "")), {}),
                settings.FSRS_TOPIC_DAILY_REVIEW_LIMIT,
            )
            for doc in docs
        ]
        eligible = [item for item in enriched if not item["daily_limit_reached"]]
        primary = [item for item in eligible if not item["is_optional"]]
        optional = [item for item in eligible if item["is_optional"]]

        available = [item for item in primary if item["is_available"]]
        locked = [item for item in primary if not item["is_available"]]
        optional_available = [item for item in optional if item["is_available"]]
        optional_locked = [item for item in optional if not item["is_available"]]

        available.sort(key=lambda item: (-item["priority_score"], item["p_mastery"], item["topic_id"]))
        locked.sort(key=lambda item: (_due_sort_key(item["locked_until"] or item["due_at"]), -item["priority_score"], item["topic_id"]))
        optional_available.sort(
            key=lambda item: (-item["priority_score"], -item["p_mastery"], item["topic_id"])
        )
        optional_locked.sort(
            key=lambda item: (
                _due_sort_key(item["locked_until"] or item["due_at"]),
                -item["priority_score"],
                item["topic_id"],
            )
        )

        selected_available = available[:daily_limit]
        remaining_primary_slots = max(0, daily_limit - len(selected_available))
        selected_locked = locked[: min(preview_limit, remaining_primary_slots)]
        selected_optional = (optional_available + optional_locked)[:optional_limit]

        for item in selected_available:
            item["is_required"] = True
            item["slot_type"] = "daily"
        for item in selected_locked:
            item["is_required"] = False
            item["slot_type"] = "preview"
        for item in selected_optional:
            item["is_required"] = False
            item["slot_type"] = "optional"

        items = selected_available + selected_locked + selected_optional
        _refresh_items_availability(items, now)
        for order, item in enumerate(items, start=1):
            item["order"] = order
        return items

    def _build_session_payload(
        self,
        *,
        user_id: str,
        course_id: str | None,
        date: str,
        candidates: list[dict],
        now: datetime,
        daily_limit: int,
        preview_limit: int,
        optional_limit: int,
        completion_stats: dict[str, dict],
        previous_session: dict | None = None,
    ) -> dict:
        """Build document study session, giữ trạng thái completed khi replan."""
        items = self._plan_session_items(
            candidates,
            now=now,
            daily_limit=daily_limit,
            preview_limit=preview_limit,
            optional_limit=optional_limit,
            completion_stats=completion_stats,
        )
        if previous_session:
            previous_items = previous_session.get("items", [])
            _carry_completed_items(items, previous_items)
            _append_missing_completed_items(
                items,
                previous_items,
                candidates,
                self.repository,
                now,
                completion_stats,
                daily_limit=daily_limit,
                optional_limit=optional_limit,
            )
        _refresh_items_availability(items, now)
        for order, item in enumerate(items, start=1):
            item["order"] = order

        available_count = sum(
            1
            for item in items
            if item["is_available"] and item.get("status") != "completed"
        )
        completed_at = previous_session.get("completed_at") if previous_session else None
        if available_count == 0 and not completed_at:
            completed_at = now
        if available_count > 0:
            completed_at = None

        return {
            "user_id": user_id,
            "course_id": course_id,
            "date": date,
            "mode": SESSION_MODE_DAILY_REVIEW,
            "status": "active" if available_count > 0 else "completed",
            "daily_limit": daily_limit,
            "preview_limit": preview_limit,
            "optional_limit": optional_limit,
            "total_backlog": len(candidates),
            "items": items,
            "topic_ids_covered": [item["topic_id"] for item in items],
            "generated_at": now,
            "started_at": previous_session.get("started_at", now) if previous_session else now,
            "completed_at": completed_at,
            "ended_at": completed_at,
        }

    @staticmethod
    def _refresh_session_availability(session: dict, now: datetime) -> dict:
        """Mở khóa item trong session nếu `due_at` đã tới hạn."""
        refreshed = {**session, "items": [dict(item) for item in session.get("items", [])]}
        changed = _refresh_items_availability(refreshed["items"], now)

        if changed and refreshed.get("status") == "completed":
            refreshed["status"] = "active"
            refreshed["completed_at"] = None
            refreshed["ended_at"] = None
        return refreshed

    def get_course_progress(self, *, user_id: str) -> "CourseProgressResponse":
        """Tính tiến độ hoàn thành từng môn học cho dashboard.

        Logic đơn giản:
        - Lấy tất cả user_topic_states của sinh viên
        - Nhóm theo course_id
        - Đếm topic có bkt.mastery_level là "very_good" hoặc "excellent"
        - Chia cho tổng số topic → ra phần trăm
        """
        from src.modules.fsrs.schemas import CourseProgressItem, CourseProgressResponse

        # Lấy tất cả trạng thái topic của user
        docs = list(self.repository.collection.find({"user_id": user_id}))

        # Nhóm các topic theo course_id
        course_groups: dict[str, list[dict]] = {}
        for doc in docs:
            course_id = to_public_id(doc.get("course_id", ""))
            if course_id not in course_groups:
                course_groups[course_id] = []
            course_groups[course_id].append(doc)

        # Tính tiến độ cho từng course
        courses: list[CourseProgressItem] = []
        for course_id, topics in course_groups.items():
            # Lấy thông tin tên + icon của course từ DB
            c_info = self.repository.get_course_info(course_id) or {}
            name = c_info.get("name", "Môn học không xác định")
            icon = c_info.get("icon", "📚")

            # Tổng số topic trong course
            total = len(topics)

            # Đếm số topic đã thành thạo (mastery_level = "very_good" hoặc "excellent")
            mastered = 0
            for doc in topics:
                bkt = doc.get("bkt") or {}
                level = bkt.get("mastery_level", "weak")
                if level in ("very_good", "excellent"):
                    mastered += 1

            # Tính phần trăm, tránh chia cho 0
            progress = round(mastered / total * 100) if total > 0 else 0

            courses.append(CourseProgressItem(
                course_id=course_id,
                name=name,
                icon=icon,
                mastered_count=mastered,
                total_count=total,
                progress=progress,
            ))

        # Sắp xếp theo phần trăm thấp nhất lên đầu (ưu tiên môn yếu)
        courses.sort(key=lambda c: c.progress)

        return CourseProgressResponse(
            student_id=user_id,
            courses=courses,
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


def _session_candidate_from_doc(
    doc: dict,
    repository: FSRSRepository,
    now: datetime,
    course_infos: dict[str, dict],
    topic_names: dict[str, str],
    completion_stats: dict,
    max_daily_attempts: int,
) -> dict:
    """Chuyển user_topic_state thành item ứng viên cho daily session."""
    bkt = doc.get("bkt") or {}
    fsrs = doc.get("fsrs") or {}
    topic_id = to_public_id(doc.get("topic_id", ""))
    course_id = to_public_id(doc.get("course_id", ""))
    mastery_level = bkt.get("mastery_level", "weak")
    is_optional = mastery_level in OPTIONAL_MASTERY_LEVELS
    p_mastery = float(bkt.get("p_know", 0.0))
    due_at = _parse_datetime(fsrs.get("due_at"))
    daily_attempts = int(completion_stats.get("count", 0))
    cooldown_until = _cooldown_until(completion_stats.get("last_completed_at"))
    due_lock_until = due_at if due_at is not None and due_at > now else None
    cooldown_lock_until = (
        cooldown_until
        if cooldown_until is not None and cooldown_until > now
        else None
    )
    locked_until = _latest_datetime(due_lock_until, cooldown_lock_until)
    is_available = locked_until is None
    daily_limit_reached = daily_attempts >= max_daily_attempts

    if course_id not in course_infos:
        c_info = repository.get_course_info(course_id) or {}
        course_infos[course_id] = {
            "name": c_info.get("name", "Môn học không xác định"),
            "icon": c_info.get("icon", "📚"),
            "color": c_info.get("color", "primary"),
        }
    if topic_id not in topic_names:
        topic_names[topic_id] = repository.get_topic_name(topic_id) or topic_id

    priority_score = _priority_score(
        mastery_level=mastery_level,
        p_mastery=p_mastery,
        due_at=due_at,
        difficulty=float(fsrs.get("difficulty", 5.0)),
        now=now,
    )

    return {
        "topic_id": topic_id,
        "topic_name": topic_names[topic_id],
        "course_id": course_id,
        "course_name": course_infos[course_id]["name"],
        "course_icon": course_infos[course_id]["icon"],
        "course_color": course_infos[course_id]["color"],
        "mastery_level": mastery_level,
        "level": _level_vi(mastery_level),
        "p_mastery": round(p_mastery, 4),
        "reason": _session_item_reason(
            mastery_level,
            is_available,
            cooldown_lock_until,
            is_optional,
        ),
        "priority_score": priority_score,
        "status": "pending" if is_available else "locked",
        "is_available": is_available,
        "is_optional": is_optional,
        "is_required": False,
        "locked_until": locked_until,
        "due_at": due_at,
        "fsrs_state": fsrs.get("state", "new"),
        "stability": float(fsrs.get("stability", 0.0)),
        "difficulty": float(fsrs.get("difficulty", 5.0)),
        "completed_at": None,
        "rating": None,
        "daily_attempts": daily_attempts,
        "max_daily_attempts": max_daily_attempts,
        "daily_limit_reached": daily_limit_reached,
        "cooldown_until": cooldown_until,
    }


def _session_response(session: dict) -> StudySessionResponse:
    """Convert document `study_sessions` thành API response."""
    items = [StudySessionItem(**item) for item in session.get("items", [])]
    return StudySessionResponse(
        session_id=to_public_id(session.get("_id", "")),
        user_id=to_public_id(session.get("user_id", "")),
        course_id=(
            to_public_id(session["course_id"])
            if session.get("course_id") is not None
            else None
        ),
        date=session.get("date", ""),
        mode=session.get("mode", SESSION_MODE_DAILY_REVIEW),
        status=session.get("status", "active"),
        daily_limit=int(session.get("daily_limit", settings.FSRS_STUDY_SESSION_DAILY_LIMIT)),
        preview_limit=int(session.get("preview_limit", settings.FSRS_STUDY_SESSION_PREVIEW_LIMIT)),
        optional_limit=int(
            session.get("optional_limit", settings.FSRS_STUDY_SESSION_OPTIONAL_LIMIT)
        ),
        available_count=sum(1 for item in items if item.is_available and item.status != "completed"),
        locked_count=sum(1 for item in items if item.status == "locked"),
        completed_count=sum(1 for item in items if item.status == "completed"),
        total_backlog=int(session.get("total_backlog", len(items))),
        items=items,
        generated_at=_parse_datetime(session.get("generated_at")) or _now_utc(),
        started_at=_parse_datetime(session.get("started_at")),
        completed_at=_parse_datetime(session.get("completed_at")),
    )


def _session_update_payload(session: dict) -> dict:
    """Payload `$set` khi cập nhật session."""
    return {
        "status": session.get("status", "active"),
        "daily_limit": session.get("daily_limit", settings.FSRS_STUDY_SESSION_DAILY_LIMIT),
        "preview_limit": session.get("preview_limit", settings.FSRS_STUDY_SESSION_PREVIEW_LIMIT),
        "optional_limit": session.get(
            "optional_limit",
            settings.FSRS_STUDY_SESSION_OPTIONAL_LIMIT,
        ),
        "total_backlog": session.get("total_backlog", 0),
        "items": session.get("items", []),
        "topic_ids_covered": session.get("topic_ids_covered", []),
        "generated_at": session.get("generated_at"),
        "completed_at": session.get("completed_at"),
        "ended_at": session.get("ended_at"),
    }


def _session_needs_replan(
    session: dict,
    daily_limit: int,
    preview_limit: int,
    optional_limit: int,
) -> bool:
    """Replan khi limit mới lớn hơn session đã materialize."""
    return (
        int(session.get("daily_limit", 0)) < daily_limit
        or int(session.get("preview_limit", 0)) < preview_limit
        or int(session.get("optional_limit", 0)) < optional_limit
    )


def _refresh_items_availability(items: list[dict], now: datetime) -> bool:
    """Mở khóa item khi hết time-lock và optional gate đã thỏa."""
    changed = False
    required_done = _required_items_completed(items)

    for item in items:
        locked_until = _parse_datetime(item.get("locked_until"))
        due_at = _parse_datetime(item.get("due_at"))
        cooldown_until = _parse_datetime(item.get("cooldown_until"))
        time_lock_until = _latest_datetime(
            locked_until if locked_until is not None and locked_until > now else None,
            due_at if due_at is not None and due_at > now else None,
            cooldown_until if cooldown_until is not None and cooldown_until > now else None,
        )

        if (
            item.get("is_optional", False)
            and item.get("status") != "completed"
            and not required_done
        ):
            if item.get("status") != "locked" or item.get("is_available", False):
                changed = True
            item["status"] = "locked"
            if time_lock_until is None:
                item["reason"] = "optional_waiting"
                item["locked_until"] = None
            else:
                item["locked_until"] = time_lock_until
            item["is_available"] = False
            continue

        if item.get("status") != "locked":
            continue

        if time_lock_until is not None:
            item["locked_until"] = time_lock_until
            item["is_available"] = False
            continue

        item["status"] = "pending"
        item["is_available"] = True
        item["locked_until"] = None
        if item.get("is_optional", False):
            item["reason"] = "optional"
        changed = True

    return changed


def _required_items_completed(items: list[dict]) -> bool:
    """True khi toàn bộ slot chính trong ngày đã completed."""
    required_items = [item for item in items if _is_required_item(item)]
    return all(item.get("status") == "completed" for item in required_items)


def _is_required_item(item: dict) -> bool:
    """Nhận diện slot chính; fallback cho session cũ chưa có `is_required`."""
    if "is_required" in item:
        return bool(item.get("is_required"))
    return not item.get("is_optional", False) and item.get("status") != "locked"


def _session_has_blocked_topic(
    session: dict,
    completion_stats: dict[str, dict],
    now: datetime,
) -> bool:
    """Replan nếu item chưa completed đã đạt quota hoặc đang cooldown."""
    max_daily_attempts = settings.FSRS_TOPIC_DAILY_REVIEW_LIMIT
    for item in session.get("items", []):
        if item.get("status") == "completed":
            continue
        topic_id = item.get("topic_id")
        stats = completion_stats.get(topic_id, {})
        if int(stats.get("count", 0)) >= max_daily_attempts:
            return True
        cooldown_until = _cooldown_until(stats.get("last_completed_at"))
        if cooldown_until is not None and cooldown_until > now:
            return True
    return False


def _session_is_stale_for_candidates(session: dict, candidates: list[dict]) -> bool:
    """True nếu BKT/FSRS state mới hơn study session đã materialize."""
    generated_at = _parse_datetime(session.get("generated_at"))
    if generated_at is None:
        return bool(candidates)

    for candidate in candidates:
        updated_at = _parse_datetime(candidate.get("updated_at"))
        if updated_at is not None and updated_at > generated_at:
            return True
    return False


def _carry_completed_items(items: list[dict], previous_items: list[dict]) -> None:
    """Giữ trạng thái completed/rating khi replan session trong cùng ngày."""
    completed_by_topic = {
        item.get("topic_id"): item
        for item in previous_items
        if item.get("status") == "completed"
    }
    for item in items:
        previous = completed_by_topic.get(item.get("topic_id"))
        if not previous:
            continue
        item["status"] = "completed"
        item["is_available"] = True
        item["completed_at"] = previous.get("completed_at")
        item["rating"] = previous.get("rating")
        item["daily_attempts"] = previous.get("daily_attempts", item.get("daily_attempts", 0))
        item["max_daily_attempts"] = previous.get(
            "max_daily_attempts",
            item.get("max_daily_attempts", settings.FSRS_TOPIC_DAILY_REVIEW_LIMIT),
        )
        item["daily_limit_reached"] = previous.get(
            "daily_limit_reached",
            item["daily_attempts"] >= item["max_daily_attempts"],
        )
        if previous.get("cooldown_until") is not None:
            item["cooldown_until"] = previous.get("cooldown_until")
        if "next_due_at" in previous:
            item["next_due_at"] = previous["next_due_at"]


def _append_missing_completed_items(
    items: list[dict],
    previous_items: list[dict],
    candidates: list[dict],
    repository: FSRSRepository,
    now: datetime,
    completion_stats: dict[str, dict],
    *,
    daily_limit: int,
    optional_limit: int,
) -> None:
    """Giữ topic đã làm trong session dù replan không còn chọn topic đó."""
    selected_topic_ids = {item.get("topic_id") for item in items}
    candidate_by_topic = {
        to_public_id(candidate.get("topic_id", "")): candidate
        for candidate in candidates
    }
    course_infos: dict[str, dict] = {}
    topic_names: dict[str, str] = {}

    for previous in previous_items:
        topic_id = previous.get("topic_id")
        if not topic_id or topic_id in selected_topic_ids:
            continue
        if previous.get("status") != "completed":
            continue

        candidate = candidate_by_topic.get(topic_id)
        if candidate:
            item = _session_candidate_from_doc(
                candidate,
                repository,
                now,
                course_infos,
                topic_names,
                completion_stats.get(topic_id, {}),
                settings.FSRS_TOPIC_DAILY_REVIEW_LIMIT,
            )
        else:
            item = dict(previous)

        item["status"] = "completed"
        item["is_available"] = True
        item["is_required"] = False
        item["slot_type"] = previous.get("slot_type", "completed_history")
        item["completed_at"] = previous.get("completed_at")
        item["rating"] = previous.get("rating")
        item["daily_attempts"] = previous.get("daily_attempts", item.get("daily_attempts", 0))
        item["max_daily_attempts"] = previous.get(
            "max_daily_attempts",
            item.get("max_daily_attempts", settings.FSRS_TOPIC_DAILY_REVIEW_LIMIT),
        )
        item["daily_limit_reached"] = previous.get(
            "daily_limit_reached",
            item["daily_attempts"] >= item["max_daily_attempts"],
        )
        if previous.get("cooldown_until") is not None:
            item["cooldown_until"] = previous.get("cooldown_until")
        if "next_due_at" in previous:
            item["next_due_at"] = previous["next_due_at"]

        _reserve_slot_for_completed_item(
            items,
            completed_item=item,
            daily_limit=daily_limit,
            optional_limit=optional_limit,
        )
        items.append(item)
        selected_topic_ids.add(topic_id)


def _reserve_slot_for_completed_item(
    items: list[dict],
    *,
    completed_item: dict,
    daily_limit: int,
    optional_limit: int,
) -> None:
    """Keep a completed topic visible without expanding the session plan."""
    if completed_item.get("is_optional", False):
        limit = optional_limit

        def same_bucket(item: dict) -> bool:
            return item.get("is_optional", False)
    else:
        limit = daily_limit

        def same_bucket(item: dict) -> bool:
            return not item.get("is_optional", False)

    if limit <= 0:
        return

    bucket_indexes = [
        index for index, item in enumerate(items)
        if same_bucket(item)
    ]
    if len(bucket_indexes) < limit:
        return

    removable_indexes = [
        index for index in bucket_indexes
        if items[index].get("status") != "completed"
    ]
    if not removable_indexes:
        return

    def removal_rank(index: int) -> tuple[int, float, int]:
        item = items[index]
        status_rank = 0 if item.get("status") == "locked" else 1
        priority = float(item.get("priority_score", 0.0))
        return (status_rank, priority, index)

    remove_index = min(removable_indexes, key=removal_rank)
    del items[remove_index]


def _priority_score(
    *,
    mastery_level: str,
    p_mastery: float,
    due_at: datetime | None,
    difficulty: float,
    now: datetime,
) -> float:
    """Điểm ưu tiên đơn giản, dễ giải thích cho daily planner."""
    mastery_weight = {
        "weak": 0.35,
        "average": 0.2,
        "good": 0.1,
    }.get(mastery_level, 0.0)
    weakness = 1 - max(0.0, min(1.0, p_mastery))
    difficulty_weight = max(0.0, min(0.1, difficulty / 100))

    if due_at is None:
        due_weight = 0.2
    else:
        days_delta = (now - due_at).total_seconds() / 86400
        due_weight = min(0.3, max(-0.2, days_delta * 0.05))

    return round(max(0.0, weakness + mastery_weight + difficulty_weight + due_weight), 4)


def _cooldown_until(last_completed_at: Any) -> datetime | None:
    """Thời điểm topic được ôn lại sau cooldown tối thiểu."""
    completed_at = _parse_datetime(last_completed_at)
    if completed_at is None:
        return None
    return completed_at + timedelta(minutes=settings.FSRS_TOPIC_REVIEW_COOLDOWN_MINUTES)


def _latest_datetime(*values: datetime | None) -> datetime | None:
    """Lấy datetime muộn nhất trong các giá trị không None."""
    present = [value for value in values if value is not None]
    if not present:
        return None
    return max(present)


def _session_item_reason(
    mastery_level: str,
    is_available: bool,
    cooldown_lock_until: datetime | None,
    is_optional: bool = False,
) -> str:
    """Reason hiển thị cho session item."""
    if is_available:
        if is_optional:
            return "optional"
        return mastery_level
    if cooldown_lock_until is not None:
        return "cooldown"
    return "upcoming"


def _level_vi(mastery_level: str) -> str:
    """Map mastery_level nội bộ sang nhãn tiếng Việt."""
    return {
        "weak": "Yếu",
        "average": "Trung bình",
        "good": "Tốt",
        "very_good": "Tốt",
        "excellent": "Thành thạo",
    }.get(mastery_level, "Yếu")


def _due_sort_key(value: datetime | None) -> datetime:
    """Sort locked item theo due_at gần nhất trước."""
    return value or datetime.max.replace(tzinfo=timezone.utc)


def _all_available_items_completed(items: list[dict]) -> bool:
    """True nếu mọi item làm được trong session đã completed."""
    available_items = [item for item in items if item.get("is_available", False)]
    return bool(available_items) and all(
        item.get("status") == "completed" for item in available_items
    )


def _parse_datetime(value: Any) -> datetime | None:
    """Parse datetime từ Mongo/Pydantic/string và chuẩn hóa UTC."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return _ensure_utc(value)
    if isinstance(value, str):
        try:
            normalized = value.replace("Z", "+00:00")
            return _ensure_utc(datetime.fromisoformat(normalized))
        except ValueError:
            return None
    return None


def _ensure_utc(value: datetime) -> datetime:
    """Chuẩn hóa datetime về UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _now_utc() -> datetime:
    """Trả thời điểm hiện tại theo UTC."""
    return datetime.now(timezone.utc)

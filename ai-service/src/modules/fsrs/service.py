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
    StudyPlanResponse,
    StudyPlanScheduledItem,
    StudyPlanOptionalItem,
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


def _now_utc() -> datetime:
    """Trả thời điểm hiện tại theo UTC."""
    return datetime.now(timezone.utc)

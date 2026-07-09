"""Repository MongoDB cho FSRS."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo.database import Database

from src.modules.bkt.repository import get_database, to_mongo_id, to_public_id


class FSRSRepository:
    """Đọc/ghi nhánh `fsrs` trong collection `user_topic_states`."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or get_database()
        self.collection = self.db["user_topic_states"]
        self.study_sessions = self.db["study_sessions"]

    def get_user_topic_state(self, *, user_id: Any, course_id: Any, topic_id: Any) -> dict | None:
        """Lấy state của một user-topic."""
        return self.collection.find_one(
            {
                "user_id": to_mongo_id(user_id),
                "course_id": to_mongo_id(course_id),
                "topic_id": to_mongo_id(topic_id),
            }
        )

    def upsert_fsrs_state(
        self,
        *,
        user_id: Any,
        course_id: Any,
        topic_id: Any,
        fsrs_payload: dict,
        updated_at: datetime,
    ) -> None:
        """Ghi nhánh FSRS mới vào `user_topic_states`."""
        self.collection.update_one(
            {
                "user_id": to_mongo_id(user_id),
                "course_id": to_mongo_id(course_id),
                "topic_id": to_mongo_id(topic_id),
            },
            {
                "$set": {
                    "user_id": to_mongo_id(user_id),
                    "course_id": to_mongo_id(course_id),
                    "topic_id": to_mongo_id(topic_id),
                    "fsrs": fsrs_payload,
                    "updated_at": updated_at,
                }
            },
            upsert=True,
        )

    def find_states_for_course(self, *, user_id: Any, course_id: Any) -> list[dict]:
        """Lấy toàn bộ user_topic_states của một user trong một course."""
        return list(
            self.collection.find(
                {
                    "user_id": to_mongo_id(user_id),
                    "course_id": to_mongo_id(course_id),
                }
            )
        )

    def find_due_states(
        self,
        *,
        user_id: Any,
        course_id: Any | None,
        now: datetime,
        limit: int,
    ) -> list[dict]:
        """Lấy các topic đã tới hạn ôn."""
        query: dict[str, Any] = {
            "user_id": to_mongo_id(user_id),
            "fsrs.due_at": {"$ne": None, "$lte": now},
        }
        if course_id is not None:
            query["course_id"] = to_mongo_id(course_id)

        return list(
            self.collection.find(query)
            .sort("fsrs.due_at", 1)
            .limit(limit)
        )

    def find_session_candidates(
        self,
        *,
        user_id: Any,
        course_id: Any | None = None,
    ) -> list[dict]:
        """Lấy các user-topic có thể đưa vào daily study session."""
        query: dict[str, Any] = {
            "user_id": to_mongo_id(user_id),
            "bkt.mastery_level": {
                "$in": ["weak", "average", "good", "very_good", "excellent"],
            },
        }
        if course_id is not None:
            query["course_id"] = to_mongo_id(course_id)

        return list(self.collection.find(query))

    def find_study_session(
        self,
        *,
        user_id: Any,
        course_id: Any | None,
        date: str,
        mode: str,
    ) -> dict | None:
        """Tìm phiên học đã materialize trong ngày."""
        query: dict[str, Any] = {
            "user_id": to_public_id(user_id),
            "course_id": to_public_id(course_id) if course_id is not None else None,
            "date": date,
            "mode": mode,
            "status": {"$in": ["active", "completed"]},
        }
        return self.study_sessions.find_one(query, sort=[("generated_at", -1)])

    def get_study_session(self, session_id: Any) -> dict | None:
        """Lấy một study session theo `_id`."""
        return self.study_sessions.find_one({"_id": to_mongo_id(session_id)})

    def create_study_session(self, payload: dict) -> dict:
        """Tạo session mới và trả lại document vừa lưu."""
        result = self.study_sessions.insert_one(payload)
        payload["_id"] = result.inserted_id
        return payload

    def update_study_session(self, session_id: Any, payload: dict) -> dict | None:
        """Cập nhật session rồi trả lại document mới nhất."""
        self.study_sessions.update_one(
            {"_id": to_mongo_id(session_id)},
            {"$set": payload},
        )
        return self.get_study_session(session_id)

    def get_topic_completion_counts_for_date(
        self,
        *,
        user_id: Any,
        date: str,
    ) -> dict[str, int]:
        """Đếm số lần từng topic đã completed trong các session của một ngày."""
        return {
            topic_id: int(stats.get("count", 0))
            for topic_id, stats in self.get_topic_completion_stats_for_date(
                user_id=user_id,
                date=date,
            ).items()
        }

    def get_topic_completion_stats_for_date(
        self,
        *,
        user_id: Any,
        date: str,
    ) -> dict[str, dict]:
        """Lấy count và thời điểm completed gần nhất của từng topic trong ngày."""
        pipeline = [
            {
                "$match": {
                    "user_id": to_public_id(user_id),
                    "date": date,
                    "items.status": "completed",
                }
            },
            {"$unwind": "$items"},
            {"$match": {"items.status": "completed"}},
            {
                "$group": {
                    "_id": "$items.topic_id",
                    "count": {"$sum": 1},
                    "last_completed_at": {"$max": "$items.completed_at"},
                }
            },
        ]
        return {
            str(row["_id"]): {
                "count": int(row["count"]),
                "last_completed_at": row.get("last_completed_at"),
            }
            for row in self.study_sessions.aggregate(pipeline)
        }

    def count_topic_completions_for_date(
        self,
        *,
        user_id: Any,
        topic_id: Any,
        date: str,
    ) -> int:
        """Đếm số lần một topic đã completed trong ngày."""
        stats = self.get_topic_completion_stats_for_date(user_id=user_id, date=date)
        return int(stats.get(to_public_id(topic_id), {}).get("count", 0))

    def get_course_info(self, course_id: Any) -> dict | None:
        """Lấy thông tin course từ DB để trả về frontend."""
        return self.db["courses"].find_one({"_id": to_mongo_id(course_id)}, {"name": 1, "icon": 1, "color": 1})

    def get_topic_name(self, topic_id: Any) -> str | None:
        """Lấy tên topic từ DB để trả về frontend."""
        topic = self.db["topics"].find_one({"_id": to_mongo_id(topic_id)}, {"name": 1})
        return topic.get("name") if topic else None

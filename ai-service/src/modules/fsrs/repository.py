"""Repository MongoDB cho FSRS."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo.database import Database

from src.modules.bkt.repository import get_database, to_mongo_id


class FSRSRepository:
    """Đọc/ghi nhánh `fsrs` trong collection `user_topic_states`."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or get_database()
        self.collection = self.db["user_topic_states"]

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

    def get_course_info(self, course_id: Any) -> dict | None:
        """Lấy thông tin course từ DB để trả về frontend."""
        return self.db["courses"].find_one({"_id": to_mongo_id(course_id)}, {"name": 1, "icon": 1, "color": 1})

    def get_topic_name(self, topic_id: Any) -> str | None:
        """Lấy tên topic từ DB để trả về frontend."""
        topic = self.db["topics"].find_one({"_id": to_mongo_id(topic_id)}, {"name": 1})
        return topic.get("name") if topic else None

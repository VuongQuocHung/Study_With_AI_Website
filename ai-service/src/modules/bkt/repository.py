"""Repository MongoDB cho BKT.

Module này gom toàn bộ thao tác đọc/ghi MongoDB mà BKT cần:
- đọc `exam_attempts`
- đọc tham số mặc định từ `topics.bkt_default_params`
- đọc/upsert trạng thái hiện tại trong `user_topic_states`

Các hàm ở đây cố tình mỏng và trực tiếp để luồng xử lý trong `tracker.py`
dễ đọc, dễ debug.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from pymongo.server_api import ServerApi

from src.core.config import settings


def to_mongo_id(value: Any) -> Any:
    """Chuyển chuỗi ObjectId hợp lệ thành ObjectId, còn lại giữ nguyên.

    Dữ liệu test cũ có thể dùng `_id` dạng string, còn Atlas thật thường dùng
    ObjectId. Helper này giúp service chạy được với cả hai kiểu.
    """
    if isinstance(value, ObjectId):
        return value
    if isinstance(value, str) and ObjectId.is_valid(value):
        return ObjectId(value)
    return value


def to_public_id(value: Any) -> str:
    """Chuyển Mongo id sang string để trả ra API."""
    return str(value)


@lru_cache(maxsize=1)
def get_database() -> Database:
    """Tạo Mongo client dùng chung cho BKT.

    Kết nối được tạo lazy khi endpoint BKT thật sự được gọi, tránh việc import
    app đã phải kết nối Mongo ngay lập tức.
    """
    if not settings.MONGODB_URL:
        raise RuntimeError("Thiếu MONGODB_URL trong môi trường chạy ai-service.")

    client = MongoClient(settings.MONGODB_URL, server_api=ServerApi("1"))
    return client[settings.MONGODB_DB_NAME]


class BKTRepository:
    """Lớp truy cập các collection MongoDB cần cho BKT."""

    def __init__(self, db: Database | None = None) -> None:
        self.db = db or get_database()

    @property
    def exam_attempts(self) -> Collection:
        """Collection lưu bài làm và đáp án cuối cùng của sinh viên."""
        return self.db["exam_attempts"]

    @property
    def topics(self) -> Collection:
        """Collection lưu metadata topic và tham số BKT mặc định."""
        return self.db["topics"]

    @property
    def user_topic_states(self) -> Collection:
        """Collection lưu state BKT/FSRS hiện tại của từng user-topic."""
        return self.db["user_topic_states"]

    def get_exam_attempt(self, exam_attempt_id: str) -> dict | None:
        """Tìm một exam_attempt theo `_id`."""
        return self.exam_attempts.find_one({"_id": to_mongo_id(exam_attempt_id)})

    def mark_exam_attempt_bkt_processed(
        self,
        *,
        exam_attempt_id: Any,
        processed_at,
        updated_topic_ids: list[Any],
    ) -> None:
        """Mark an attempt as BKT-processed so retries do not double count it."""
        self.exam_attempts.update_one(
            {"_id": to_mongo_id(exam_attempt_id)},
            {
                "$set": {
                    "bkt_processed_at": processed_at,
                    "bkt_updated_topic_ids": [to_public_id(topic_id) for topic_id in updated_topic_ids],
                }
            },
        )

    def get_topic_default_params(self, topic_id: Any) -> dict | None:
        """Lấy `bkt_default_params` của topic nếu collection topics có khai báo."""
        topic = self.topics.find_one({"_id": to_mongo_id(topic_id)})
        if not topic:
            return None
        return topic.get("bkt_default_params")

    def get_topic_name(self, topic_id: Any) -> str | None:
        """Lấy tên hiển thị của topic từ MongoDB.

        Collection `topics` là source of truth cho taxonomy, vì vậy các module
        khác không nên hard-code bảng topic_id → name trong code.
        """
        topic = self.topics.find_one(
            {"_id": to_mongo_id(topic_id)},
            {"name": 1},
        )
        if not topic:
            return None
        return topic.get("name")

    def get_user_topic_state(
        self,
        *,
        user_id: Any,
        course_id: Any,
        topic_id: Any,
    ) -> dict | None:
        """Lấy state hiện tại của một user-topic."""
        return self.user_topic_states.find_one(
            {
                "user_id": to_mongo_id(user_id),
                "course_id": to_mongo_id(course_id),
                "topic_id": to_mongo_id(topic_id),
            }
        )

    def upsert_user_topic_state(
        self,
        *,
        user_id: Any,
        course_id: Any,
        topic_id: Any,
        bkt_payload: dict,
        is_review_optional: bool,
        updated_at,
    ) -> None:
        """Ghi state BKT mới vào `user_topic_states`.

        Hàm chỉ cập nhật nhánh `bkt`, `is_review_optional` và `updated_at`.
        Nhánh `fsrs` nếu đã tồn tại sẽ được giữ nguyên.
        """
        self.user_topic_states.update_one(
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
                    "bkt": bkt_payload,
                    "is_review_optional": is_review_optional,
                    "updated_at": updated_at,
                },
                "$setOnInsert": {
                    "fsrs": {
                        "state": "new",
                        "difficulty": 5.0,
                        "stability": 0.0,
                        "retrievability": 0.0,
                        "reps": 0,
                        "lapses": 0,
                        "scheduled_days": 0,
                        "elapsed_days": 0,
                        "last_review_at": None,
                        "due_at": None,
                    }
                },
            },
            upsert=True,
        )

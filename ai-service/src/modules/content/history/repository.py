"""MongoDB repository cho lịch sử hội thoại của Content RAG."""

from __future__ import annotations

from datetime import UTC, datetime

from pymongo import ASCENDING, DESCENDING
from pymongo.collection import Collection
from pymongo.database import Database

from src.modules.bkt.repository import get_database
from src.modules.content.history.models import ChatMessage, ChatRole

_COLLECTION_NAME = "chat_history"


class ChatHistoryRepository:
    """Đọc/ghi message theo cặp ``user_id`` và ``session_id``."""

    def __init__(self, db: Database | None = None) -> None:
        self._db = db
        self._indexes_ready = False

    @property
    def collection(self) -> Collection:
        database = self._db if self._db is not None else get_database()
        collection = database[_COLLECTION_NAME]
        if not self._indexes_ready:
            collection.create_index(
                [
                    ("user_id", ASCENDING),
                    ("session_id", ASCENDING),
                    ("created_at", DESCENDING),
                ],
                name="user_session_created_at",
            )
            self._indexes_ready = True
        return collection

    def add_message(
        self,
        *,
        user_id: str,
        session_id: str,
        role: ChatRole,
        content: str,
        is_complete: bool = True,
    ) -> None:
        """Thêm một message; không ghi đè dữ liệu của session cũ."""
        if role not in ("user", "assistant"):
            raise ValueError(f"Chat role không hợp lệ: {role}")
        if not content.strip():
            return

        self.collection.insert_one(
            {
                "user_id": str(user_id),
                "session_id": session_id,
                "role": role,
                "content": content,
                "created_at": datetime.now(UTC),
                "is_complete": is_complete,
            }
        )

    def get_recent_messages(
        self,
        *,
        user_id: str,
        session_id: str,
        limit: int = 10,
    ) -> list[ChatMessage]:
        """Lấy các message hoàn chỉnh gần nhất, trả về theo thứ tự thời gian."""
        if limit <= 0:
            return []

        cursor = (
            self.collection.find(
                {
                    "user_id": str(user_id),
                    "session_id": session_id,
                    "is_complete": {"$ne": False},
                },
                {
                    "_id": 0,
                    "role": 1,
                    "content": 1,
                    "created_at": 1,
                    "is_complete": 1,
                },
            )
            .sort([("created_at", DESCENDING), ("_id", DESCENDING)])
            .limit(limit)
        )

        documents = list(cursor)
        documents.reverse()
        return [
            ChatMessage(
                role=document["role"],
                content=document["content"],
                created_at=document.get("created_at"),
                is_complete=document.get("is_complete", True),
            )
            for document in documents
        ]

    def list_sessions(
        self,
        *,
        user_id: str,
        limit: int = 50,
    ) -> list[dict]:
        """Liệt kê các session gần nhất của user, không trộn giữa các user."""
        if limit <= 0:
            return []

        pipeline = [
            {
                "$match": {
                    "user_id": str(user_id),
                    "is_complete": {"$ne": False},
                }
            },
            {"$sort": {"created_at": ASCENDING, "_id": ASCENDING}},
            {
                "$group": {
                    "_id": "$session_id",
                    "title": {"$first": "$content"},
                    "created_at": {"$first": "$created_at"},
                    "updated_at": {"$last": "$created_at"},
                    "message_count": {"$sum": 1},
                }
            },
            {"$sort": {"updated_at": DESCENDING}},
            {"$limit": limit},
            {
                "$project": {
                    "_id": 0,
                    "session_id": "$_id",
                    "title": 1,
                    "created_at": 1,
                    "updated_at": 1,
                    "message_count": 1,
                }
            },
        ]
        return list(self.collection.aggregate(pipeline))

    def get_session_messages(
        self,
        *,
        user_id: str,
        session_id: str,
        limit: int = 100,
    ) -> list[ChatMessage]:
        """Lấy message để hiển thị khi user mở một session trong sidebar."""
        return self.get_recent_messages(
            user_id=user_id,
            session_id=session_id,
            limit=limit,
        )

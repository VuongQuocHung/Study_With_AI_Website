from __future__ import annotations

from datetime import UTC, datetime, timedelta

from src.modules.content.generation.prompt_builder import build_qa_prompt
from src.modules.content.history.models import ChatMessage
from src.modules.content.history.repository import ChatHistoryRepository
from src.modules.content.student.profile import StudentProfile


class _FakeCursor:
    def __init__(self, documents: list[dict]) -> None:
        self.documents = documents
        self.sort_spec = None
        self.limit_value = None

    def sort(self, spec):
        self.sort_spec = spec
        return self

    def limit(self, value: int):
        self.limit_value = value
        self.documents = self.documents[:value]
        return self

    def __iter__(self):
        return iter(self.documents)


class _FakeCollection:
    def __init__(
        self,
        query_documents: list[dict] | None = None,
        session_documents: list[dict] | None = None,
    ) -> None:
        self.query_documents = query_documents or []
        self.session_documents = session_documents or []
        self.inserted: list[dict] = []
        self.indexes: list[tuple] = []
        self.last_filter = None
        self.last_pipeline = None

    def create_index(self, spec, name: str):
        self.indexes.append((spec, name))

    def insert_one(self, document: dict):
        self.inserted.append(document)

    def find(self, query: dict, projection: dict):
        del projection
        self.last_filter = query
        return _FakeCursor(list(self.query_documents))

    def aggregate(self, pipeline: list[dict]):
        self.last_pipeline = pipeline
        return list(self.session_documents)


class _FakeDatabase:
    def __init__(self, collection: _FakeCollection) -> None:
        self.collection = collection

    def __getitem__(self, name: str):
        assert name == "chat_history"
        return self.collection


def test_repository_stores_user_and_session_without_overwriting() -> None:
    collection = _FakeCollection()
    repository = ChatHistoryRepository(db=_FakeDatabase(collection))

    repository.add_message(
        user_id="user-1",
        session_id="session-new",
        role="user",
        content="Mảng là gì?",
    )

    assert len(collection.inserted) == 1
    assert collection.inserted[0]["user_id"] == "user-1"
    assert collection.inserted[0]["session_id"] == "session-new"
    assert collection.inserted[0]["role"] == "user"
    assert collection.inserted[0]["content"] == "Mảng là gì?"
    assert collection.indexes[0][1] == "user_session_created_at"


def test_repository_reads_only_current_session_in_chronological_order() -> None:
    now = datetime.now(UTC)
    collection = _FakeCollection(
        [
            {
                "role": "assistant",
                "content": "Đây là câu trả lời.",
                "created_at": now,
                "is_complete": True,
            },
            {
                "role": "user",
                "content": "Đây là câu hỏi.",
                "created_at": now - timedelta(seconds=1),
                "is_complete": True,
            },
        ]
    )
    repository = ChatHistoryRepository(db=_FakeDatabase(collection))

    messages = repository.get_recent_messages(
        user_id="user-1",
        session_id="session-current",
        limit=10,
    )

    assert collection.last_filter == {
        "user_id": "user-1",
        "session_id": "session-current",
        "is_complete": {"$ne": False},
    }
    assert [message.role for message in messages] == ["user", "assistant"]


def test_qa_prompt_contains_conversation_history() -> None:
    history = [
        ChatMessage(role="user", content="Giải thích cây nhị phân"),
        ChatMessage(role="assistant", content="Cây nhị phân có tối đa hai nút con."),
    ]

    prompt = build_qa_prompt(
        "Nó được duyệt như thế nào?",
        [],
        StudentProfile("user-1"),
        conversation_history=history,
    )

    assert "Sinh viên: Giải thích cây nhị phân" in prompt
    assert "Trợ lý: Cây nhị phân có tối đa hai nút con." in prompt
    assert "Nó được duyệt như thế nào?" in prompt


def test_repository_lists_sessions_for_requested_user() -> None:
    session = {
        "session_id": "session-2",
        "title": "Cây AVL là gì?",
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
        "message_count": 4,
    }
    collection = _FakeCollection(session_documents=[session])
    repository = ChatHistoryRepository(db=_FakeDatabase(collection))

    sessions = repository.list_sessions(user_id="user-1", limit=20)

    assert sessions == [session]
    assert collection.last_pipeline[0] == {
        "$match": {
            "user_id": "user-1",
            "is_complete": {"$ne": False},
        }
    }
    assert collection.last_pipeline[4] == {"$limit": 20}

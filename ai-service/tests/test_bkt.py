"""Integration tests cho BKT với MongoDB thật.

File test này cố tình đi qua MongoDB Atlas thay vì fake repository:
- đọc một topic thật từ collection `topics`
- tạo một `exam_attempt` tạm
- chạy `BKTAttemptProcessor`
- kiểm tra `user_topic_states` được upsert đúng
- cleanup dữ liệu tạm sau khi test xong

Yêu cầu:
    MONGODB_URL phải có trong môi trường, `ai-service/.env`, hoặc
    `database/.env`.
"""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

import pytest
from bson import ObjectId
from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]
AI_SERVICE_DIR = ROOT_DIR / "ai-service"
DATABASE_DIR = ROOT_DIR / "database"

# Load env trước khi import các module src.* vì src.core.config tạo settings
# ngay tại import time.
load_dotenv(AI_SERVICE_DIR / ".env", override=False)
load_dotenv(DATABASE_DIR / ".env", override=False)

from src.modules.bkt.repository import BKTRepository  # noqa: E402
from src.modules.bkt.tracker import BKTAttemptProcessor  # noqa: E402


def _require_mongodb_url() -> None:
    """Skip test nếu chưa cấu hình MongoDB URL."""
    if not os.getenv("MONGODB_URL"):
        pytest.skip("Thiếu MONGODB_URL; thêm vào ai-service/.env hoặc database/.env.")


def _get_topic_for_test(repository: BKTRepository) -> dict:
    """Lấy một topic thật có thể dùng để tạo attempt tạm."""
    topic = repository.topics.find_one({"bkt_default_params": {"$exists": True}})
    if topic is None:
        topic = repository.topics.find_one()
    if topic is None:
        pytest.skip("Collection topics đang rỗng; không có topic để test BKT.")
    if "course_id" not in topic:
        pytest.skip("Topic test không có course_id.")
    return topic


def test_mongodb_connection_for_bkt() -> None:
    """BKT repository phải kết nối được MongoDB thật."""
    _require_mongodb_url()
    repository = BKTRepository()

    repository.db.client.admin.command("ping")
    assert repository.db.name


def test_process_temp_exam_attempt_updates_user_topic_states() -> None:
    """Chạy BKT với exam_attempt tạm và kiểm tra user_topic_states thật.

    Test này có ghi dữ liệu tạm vào MongoDB, nhưng sẽ cleanup ở cuối test.
    """
    _require_mongodb_url()
    repository = BKTRepository()
    topic = _get_topic_for_test(repository)

    user_id = ObjectId()
    exam_attempt_id = ObjectId()
    exam_id = ObjectId()
    course_id = topic["course_id"]
    topic_id = topic["_id"]
    now = datetime.now(timezone.utc)

    temp_attempt = {
        "_id": exam_attempt_id,
        "user_id": user_id,
        "exam_id": exam_id,
        "course_id": course_id,
        "attempt_number": 1,
        "status": "submitted",
        "score": 0.5,
        "total_questions": 2,
        "correct_count": 1,
        "accuracy": 0.5,
        "answers": [
            {
                "question_id": ObjectId(),
                "topic_ids": [topic_id],
                "correct_option_ids": ["A"],
                "selected_option_ids": ["A"],
                "is_correct": True,
            },
            {
                "question_id": ObjectId(),
                "topic_ids": [topic_id],
                "correct_option_ids": ["B"],
                "selected_option_ids": [],
                "is_correct": False,
            },
        ],
        "started_at": now,
        "submitted_at": now,
        "duration_ms": 120000,
    }

    try:
        repository.exam_attempts.insert_one(temp_attempt)

        result = BKTAttemptProcessor(repository=repository).process_attempt(
            str(exam_attempt_id)
        )

        assert result.exam_attempt_id == str(exam_attempt_id)
        assert result.user_id == str(user_id)
        assert result.course_id == str(course_id)
        assert len(result.updated_topics) == 1

        update = result.updated_topics[0]
        assert update.topic_id == str(topic_id)
        assert update.num_observations == 2
        assert update.correct_observations == 1
        assert update.incorrect_observations == 0
        assert update.skipped_observations == 1
        assert 0 <= update.p_know <= 1
        assert update.mastery_level in {
            "weak",
            "average",
            "good",
            "very_good",
            "excellent",
        }

        saved_state = repository.get_user_topic_state(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
        )
        assert saved_state is not None
        assert saved_state["bkt"]["p_know"] == update.p_know
        assert saved_state["bkt"]["num_observations"] == 2
        assert saved_state["bkt"]["skipped_observations"] == 1
        assert saved_state["fsrs"]["state"] == "new"

    finally:
        repository.exam_attempts.delete_one({"_id": exam_attempt_id})
        repository.user_topic_states.delete_one(
            {
                "user_id": user_id,
                "course_id": course_id,
                "topic_id": topic_id,
            }
        )

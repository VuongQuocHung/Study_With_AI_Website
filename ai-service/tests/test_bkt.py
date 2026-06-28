"""Tests cho BKT mới dựa trên exam_attempt answers."""

from src.modules.bkt.model import BKTParams, mastery_level_for, update_p_know
from src.modules.bkt.tracker import BKTAttemptProcessor


class FakeRepository:
    """Repository giả dùng để test processor mà không cần MongoDB."""

    def __init__(self):
        self.state = None
        self.saved = []

    def get_exam_attempt(self, exam_attempt_id):
        return {
            "_id": exam_attempt_id,
            "user_id": "u1",
            "course_id": "c1",
            "status": "submitted",
            "answers": [
                {
                    "question_id": "q1",
                    "topic_ids": ["t1"],
                    "correct_option_ids": ["A"],
                    "selected_option_ids": ["A"],
                    "is_correct": True,
                },
                {
                    "question_id": "q2",
                    "topic_ids": ["t1"],
                    "correct_option_ids": ["B"],
                    "selected_option_ids": [],
                    "is_correct": False,
                },
            ],
        }

    def get_topic_default_params(self, topic_id):
        return {
            "p_init": 0.2,
            "p_transit": 0.25,
            "p_slip": 0.08,
            "p_guess": 0.25,
        }

    def get_user_topic_state(self, **kwargs):
        return self.state

    def upsert_user_topic_state(self, **kwargs):
        self.saved.append(kwargs)


def test_update_correct_is_higher_than_wrong():
    """Câu đúng phải tạo p_know cao hơn câu sai nếu cùng trạng thái đầu."""
    params = BKTParams()
    after_correct = update_p_know(0.3, True, params)
    after_wrong = update_p_know(0.3, False, params)

    assert after_correct > after_wrong


def test_mastery_level_thresholds():
    """Mastery level phải đúng 5 mức của hệ thống."""
    assert mastery_level_for(0.1) == "weak"
    assert mastery_level_for(0.4) == "average"
    assert mastery_level_for(0.6) == "good"
    assert mastery_level_for(0.75) == "very_good"
    assert mastery_level_for(0.9) == "excellent"


def test_process_attempt_counts_skipped_separately():
    """Bỏ qua được đếm riêng nhưng vẫn làm p_know giảm như một câu sai."""
    repo = FakeRepository()
    processor = BKTAttemptProcessor(repository=repo)

    result = processor.process_attempt("attempt-1")
    topic = result.updated_topics[0]

    assert topic.topic_id == "t1"
    assert topic.num_observations == 2
    assert topic.correct_observations == 1
    assert topic.incorrect_observations == 0
    assert topic.skipped_observations == 1
    assert len(repo.saved) == 1

"""BKT service mới dựa trên `exam_attempts` và `user_topic_states`.

Luồng chính:
1. Sinh viên nộp bài, backend đã có document trong `exam_attempts`.
2. BKT đọc `answers` của attempt đó.
3. Mỗi answer tạo một hoặc nhiều observation theo `topic_ids`.
4. Với mỗi topic, BKT cập nhật `p_know` từ state cũ trong `user_topic_states`.
5. State mới được upsert lại vào `user_topic_states.bkt`.

Lưu ý quan trọng:
- BKT chỉ chạy cho attempt có status `submitted` hoặc `timed_out`.
- Đáp án bỏ qua vẫn được đưa vào thuật toán như một câu sai.
- Một câu hỏi có nhiều topic thì mỗi topic nhận một observation riêng.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from src.modules.bkt.model import (
    BKTParams,
    is_review_optional_for,
    mastery_level_for,
    update_p_know_batch,
)
from src.modules.bkt.repository import BKTRepository, to_public_id
from src.modules.bkt.schemas import BKTAttemptResult, BKTTopicUpdate


@dataclass
class TopicObservation:
    """Một quan sát đúng/sai của sinh viên trên một topic."""

    is_correct: bool
    is_skipped: bool


MASTERY_RANK = {
    "weak": 0,
    "average": 1,
    "good": 2,
    "very_good": 3,
    "excellent": 4,
}

MASTERY_LEVEL_CAPS = {
    "weak": 0.399999,
    "average": 0.599999,
    "good": 0.749999,
    "very_good": 0.899999,
    "excellent": 1.0,
}
MASTERY_LEVEL_BY_RANK = {rank: level for level, rank in MASTERY_RANK.items()}

MAX_MASTERY_LEVEL_GAIN_PER_ATTEMPT = 1
NO_INCREASE_ACCURACY_THRESHOLD = 0.2
NO_LEVEL_UP_ACCURACY_THRESHOLD = 0.4


class BKTAttemptProcessor:
    """Điều phối việc chạy BKT cho một exam_attempt."""

    def __init__(self, repository: BKTRepository | None = None) -> None:
        self.repository = repository or BKTRepository()

    def process_attempt(self, exam_attempt_id: str) -> BKTAttemptResult:
        """Chạy BKT cho toàn bộ answers của một exam_attempt.

        Args:
            exam_attempt_id: `_id` của document trong collection
                `exam_attempts`. Có thể là ObjectId string hoặc string id.

        Returns:
            `BKTAttemptResult` chứa danh sách topic vừa được cập nhật.

        Raises:
            ValueError: Nếu attempt không tồn tại hoặc vẫn đang in_progress.
        """
        attempt = self.repository.get_exam_attempt(exam_attempt_id)
        if not attempt:
            raise ValueError(f"Không tìm thấy exam_attempt: {exam_attempt_id}")

        status = attempt.get("status")
        if status not in {"submitted", "timed_out"}:
            raise ValueError(
                "BKT chỉ xử lý attempt đã submitted hoặc timed_out; "
                f"status hiện tại là {status!r}."
            )

        user_id = attempt["user_id"]
        course_id = attempt["course_id"]
        if attempt.get("bkt_processed_at"):
            return BKTAttemptResult(
                exam_attempt_id=to_public_id(attempt["_id"]),
                user_id=to_public_id(user_id),
                course_id=to_public_id(course_id),
                updated_topics=[],
            )

        observations_by_topic = self._collect_observations(attempt.get("answers", []))

        updated_topics = [
            self._update_topic(
                user_id=user_id,
                course_id=course_id,
                topic_id=topic_id,
                observations=observations,
            )
            for topic_id, observations in observations_by_topic.items()
        ]
        self.repository.mark_exam_attempt_bkt_processed(
            exam_attempt_id=attempt["_id"],
            processed_at=datetime.now(timezone.utc),
            updated_topic_ids=list(observations_by_topic.keys()),
        )

        return BKTAttemptResult(
            exam_attempt_id=to_public_id(attempt["_id"]),
            user_id=to_public_id(user_id),
            course_id=to_public_id(course_id),
            updated_topics=updated_topics,
        )

    def _collect_observations(
        self,
        answers: list[dict],
    ) -> dict[Any, list[TopicObservation]]:
        """Gom answers thành observation theo topic.

        Mỗi answer có thể chứa nhiều `topic_ids`, vì vậy một answer có thể
        tạo nhiều observation. Nếu `selected_option_ids` rỗng hoặc thiếu,
        answer được xem là bỏ qua; BKT vẫn xử lý như sai nhưng thống kê riêng
        bằng `skipped_observations`.
        """
        observations_by_topic: dict[Any, list[TopicObservation]] = defaultdict(list)

        for answer in answers:
            topic_ids = answer.get("topic_ids") or []
            if not topic_ids:
                continue

            selected_option_ids = answer.get("selected_option_ids") or []
            is_skipped = len(selected_option_ids) == 0
            is_correct = False if is_skipped else self._answer_is_correct(answer)

            observation = TopicObservation(
                is_correct=is_correct,
                is_skipped=is_skipped,
            )

            for topic_id in topic_ids:
                observations_by_topic[topic_id].append(observation)

        return observations_by_topic

    @staticmethod
    def _answer_is_correct(answer: dict) -> bool:
        """Xác định answer đúng/sai.

        Nếu document đã snapshot `is_correct`, dùng trực tiếp giá trị đó.
        Nếu chưa có, so sánh tập `selected_option_ids` với
        `correct_option_ids`. So sánh theo tập để hỗ trợ cả single choice và
        multiple choice.
        """
        if "is_correct" in answer:
            return bool(answer["is_correct"])

        selected = {str(option_id) for option_id in answer.get("selected_option_ids", [])}
        correct = {str(option_id) for option_id in answer.get("correct_option_ids", [])}
        return bool(selected) and selected == correct

    def _update_topic(
        self,
        *,
        user_id: Any,
        course_id: Any,
        topic_id: Any,
        observations: list[TopicObservation],
    ) -> BKTTopicUpdate:
        """Cập nhật BKT cho một topic và ghi lại vào MongoDB."""
        current_state = self.repository.get_user_topic_state(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
        )

        params = self._resolve_params(topic_id, current_state)
        bkt_state = (current_state or {}).get("bkt", {})

        previous_p_know = float(bkt_state.get("p_know", params.p_init))
        p_know = previous_p_know

        correct_count = int(bkt_state.get("correct_observations", 0))
        incorrect_count = int(bkt_state.get("incorrect_observations", 0))
        skipped_count = int(bkt_state.get("skipped_observations", 0))

        attempt_correct_count = 0
        attempt_incorrect_count = 0
        attempt_skipped_count = 0
        for observation in observations:
            if observation.is_skipped:
                skipped_count += 1
                attempt_skipped_count += 1
            elif observation.is_correct:
                correct_count += 1
                attempt_correct_count += 1
            else:
                incorrect_count += 1
                attempt_incorrect_count += 1

        attempt_total = len(observations)
        attempt_accuracy = attempt_correct_count / attempt_total if attempt_total else 0.0
        candidate_p_know = update_p_know_batch(
            previous_p_know,
            [observation.is_correct for observation in observations],
            params,
        )
        updated_at = datetime.now(timezone.utc)
        attempt_date = updated_at.date().isoformat()
        p_know, guardrail_applied = self._apply_attempt_guardrails(
            previous_p_know=previous_p_know,
            candidate_p_know=candidate_p_know,
            attempt_accuracy=attempt_accuracy,
            last_level_increase_date=bkt_state.get("last_level_increase_date"),
            attempt_date=attempt_date,
        )

        num_observations = correct_count + incorrect_count + skipped_count
        previous_level = mastery_level_for(previous_p_know)
        mastery_level = mastery_level_for(p_know)
        is_review_optional = is_review_optional_for(mastery_level)
        last_level_increase_date = bkt_state.get("last_level_increase_date")
        last_level_increase_at = bkt_state.get("last_level_increase_at")
        if MASTERY_RANK[mastery_level] > MASTERY_RANK[previous_level]:
            last_level_increase_date = attempt_date
            last_level_increase_at = updated_at

        bkt_payload = {
            "p_know": round(p_know, 6),
            "mastery_level": mastery_level,
            "p_init": params.p_init,
            "p_transit": params.p_transit,
            "p_slip": params.p_slip,
            "p_guess": params.p_guess,
            "num_observations": num_observations,
            "correct_observations": correct_count,
            "incorrect_observations": incorrect_count,
            "skipped_observations": skipped_count,
            "last_attempt_observations": attempt_total,
            "last_attempt_correct_observations": attempt_correct_count,
            "last_attempt_incorrect_observations": attempt_incorrect_count,
            "last_attempt_skipped_observations": attempt_skipped_count,
            "last_attempt_accuracy": round(attempt_accuracy, 6),
            "candidate_p_know": round(candidate_p_know, 6),
            "guardrail_applied": guardrail_applied,
            "last_level_increase_date": last_level_increase_date,
            "last_level_increase_at": last_level_increase_at,
            "update_mode": "batch_attempt",
        }

        self.repository.upsert_user_topic_state(
            user_id=user_id,
            course_id=course_id,
            topic_id=topic_id,
            bkt_payload=bkt_payload,
            is_review_optional=is_review_optional,
            updated_at=updated_at,
        )

        return BKTTopicUpdate(
            user_id=to_public_id(user_id),
            course_id=to_public_id(course_id),
            topic_id=to_public_id(topic_id),
            previous_p_know=round(previous_p_know, 6),
            p_know=round(p_know, 6),
            mastery_level=mastery_level,
            p_init=params.p_init,
            p_transit=params.p_transit,
            p_slip=params.p_slip,
            p_guess=params.p_guess,
            num_observations=num_observations,
            correct_observations=correct_count,
            incorrect_observations=incorrect_count,
            skipped_observations=skipped_count,
            is_review_optional=is_review_optional,
            updated_at=updated_at,
        )

    @staticmethod
    def _apply_attempt_guardrails(
        *,
        previous_p_know: float,
        candidate_p_know: float,
        attempt_accuracy: float,
        last_level_increase_date: str | None = None,
        attempt_date: str | None = None,
    ) -> tuple[float, bool]:
        """Chặn mastery tăng bất hợp lý khi attempt hiện tại có accuracy thấp.

        - Dưới 20%: không cho tăng `p_know`.
        - Dưới 40%: không cho nhảy sang mastery level cao hơn.
        - Mỗi attempt chỉ được tăng tối đa 1 mastery level.
        - Nếu hôm nay topic đã tăng level rồi, các attempt sau không được
          tăng tiếp level; giảm level vẫn được phép.
        """
        if attempt_accuracy < NO_INCREASE_ACCURACY_THRESHOLD:
            return min(candidate_p_know, previous_p_know), candidate_p_know > previous_p_know

        previous_level = mastery_level_for(previous_p_know)
        candidate_level = mastery_level_for(candidate_p_know)
        previous_rank = MASTERY_RANK[previous_level]
        candidate_rank = MASTERY_RANK[candidate_level]

        if (
            attempt_accuracy < NO_LEVEL_UP_ACCURACY_THRESHOLD
            and candidate_rank > previous_rank
        ):
            capped = min(candidate_p_know, MASTERY_LEVEL_CAPS[previous_level])
            return capped, capped != candidate_p_know

        if (
            attempt_date
            and last_level_increase_date == attempt_date
            and candidate_rank > previous_rank
        ):
            capped = min(candidate_p_know, MASTERY_LEVEL_CAPS[previous_level])
            return capped, capped != candidate_p_know

        max_allowed_rank = min(
            previous_rank + MAX_MASTERY_LEVEL_GAIN_PER_ATTEMPT,
            MASTERY_RANK["excellent"],
        )
        if candidate_rank > max_allowed_rank:
            max_allowed_level = MASTERY_LEVEL_BY_RANK[max_allowed_rank]
            capped = min(candidate_p_know, MASTERY_LEVEL_CAPS[max_allowed_level])
            return capped, capped != candidate_p_know

        return candidate_p_know, False

    def _resolve_params(self, topic_id: Any, current_state: dict | None) -> BKTParams:
        """Lấy tham số BKT theo thứ tự ưu tiên state cũ → topic (MongoDB) → default."""
        bkt_state = (current_state or {}).get("bkt", {})
        if all(key in bkt_state for key in ("p_init", "p_transit", "p_slip", "p_guess")):
            return BKTParams(
                p_init=bkt_state["p_init"],
                p_transit=bkt_state["p_transit"],
                p_slip=bkt_state["p_slip"],
                p_guess=bkt_state["p_guess"],
            )

        topic_params = self.repository.get_topic_default_params(topic_id) or {}
        return BKTParams(
            p_init=topic_params.get("p_init", BKTParams.p_init),
            p_transit=topic_params.get("p_transit", BKTParams.p_transit),
            p_slip=topic_params.get("p_slip", BKTParams.p_slip),
            p_guess=topic_params.get("p_guess", BKTParams.p_guess),
        )

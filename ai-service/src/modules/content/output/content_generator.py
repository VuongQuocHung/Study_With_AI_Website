from __future__ import annotations

from datetime import date, timedelta

from src.modules.content.models.schemas import ReviewSession, SearchResult
from src.modules.content.student.profile import StudentProfile

# Interval mặc định (ngày) theo mức độ nắm vững topic
_WEAK_INTERVAL_DAYS = 1
_AVERAGE_INTERVAL_DAYS = 3
_MASTERED_INTERVAL_DAYS = 7

# Ngưỡng điểm (lấy từ study_history) để phân loại mức độ nắm vững
_MASTERED_SCORE_THRESHOLD = 0.85
_AVERAGE_SCORE_THRESHOLD = 0.6


def generate_study_notes(
    topic: str, profile: StudentProfile, chunks: list[SearchResult]
) -> str:
    """Sinh nội dung ôn tập dạng Markdown cho một chủ đề.

    Nội dung bao gồm: định nghĩa, giải thích từng bước,
    ví dụ minh họa, và đoạn code nếu topic liên quan đến lập trình.
    Độ sâu được điều chỉnh theo ability_level của sinh viên:
    - beginner: giải thích đơn giản, nhiều ví dụ trực quan
    - intermediate: cân bằng lý thuyết và thực hành
    - advanced: đi sâu vào chi tiết, edge cases, complexity analysis

    Args:
        topic: Chủ đề cần sinh nội dung ôn tập.
        profile: Profile sinh viên để điều chỉnh độ sâu.
        chunks: Danh sách chunk liên quan làm nguồn tham khảo.

    Returns:
        Chuỗi Markdown có thể render trực tiếp trên UI.
    """
    pass


def generate_spaced_repetition_plan(
    topics: list[str], profile: StudentProfile
) -> list[ReviewSession]:
    """Lập lịch ôn tập theo phương pháp spaced repetition (thuật toán SM-2).

    Topic yếu sẽ được ưu tiên với interval ngắn hơn (VD: 1 ngày).
    Topic đã nắm vững sẽ có interval dài hơn (VD: 7 ngày, 14 ngày).

    Dựa trên study_history trong profile để tính interval phù hợp.
    Nếu chưa có lịch sử, dùng interval mặc định (1 ngày cho topic yếu,
    3 ngày cho topic trung bình).

    Args:
        topics: Danh sách tên topic cần lập lịch ôn tập.
        profile: Profile sinh viên chứa lịch sử học và weak_topics.

    Returns:
        Danh sách ReviewSession, mỗi item có: topic, review_date,
        interval_days, priority. Sắp xếp theo priority giảm dần.
    """
    weak_topics = set(profile.get_weak_topics())

    # Lấy điểm gần nhất theo từng topic từ study_history (nếu có)
    latest_scores: dict[str, float] = {}
    for entry in profile.study_history:
        latest_scores[entry["topic"]] = entry["score"]

    today = date.today()
    sessions: list[ReviewSession] = []

    for topic in topics:
        if topic in weak_topics:
            interval_days, priority = _WEAK_INTERVAL_DAYS, 1.0
        else:
            score = latest_scores.get(topic)
            if score is None:
                interval_days, priority = _AVERAGE_INTERVAL_DAYS, 0.5
            elif score < _AVERAGE_SCORE_THRESHOLD:
                interval_days, priority = _WEAK_INTERVAL_DAYS, 1.0
            elif score < _MASTERED_SCORE_THRESHOLD:
                interval_days, priority = _AVERAGE_INTERVAL_DAYS, 0.5
            else:
                interval_days, priority = _MASTERED_INTERVAL_DAYS, 0.2

        sessions.append(
            ReviewSession(
                topic=topic,
                review_date=today + timedelta(days=interval_days),
                interval_days=interval_days,
                priority=priority,
            )
        )

    sessions.sort(key=lambda s: s.priority, reverse=True)
    return sessions

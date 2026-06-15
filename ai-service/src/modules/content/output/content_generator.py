from __future__ import annotations

from models.schemas import ReviewSession, SearchResult
from student.profile import StudentProfile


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
    pass

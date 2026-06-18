from __future__ import annotations

from models.schemas import AssessmentResult, Quiz


def evaluate_quiz(quiz: Quiz, answers: list[int]) -> AssessmentResult:
    """Chấm bài quiz và trả về kết quả có cấu trúc.

    So sánh đáp án sinh viên với đáp án đúng trong quiz.questions,
    tính điểm tổng và điểm theo từng topic.

    Args:
        quiz: Quiz object chứa đáp án đúng và tag topic cho từng câu.
        answers: Danh sách index đáp án sinh viên chọn (0-based),
                 cùng thứ tự với quiz.questions.

    Returns:
        AssessmentResult với: total_score, topic_scores (điểm từng topic),
        ability_level (suy ra từ điểm tổng), weak_topics (topic có điểm thấp).

    Raises:
        ValueError: Nếu số lượng answers không khớp với số câu hỏi trong quiz.
    """
    pass


def determine_ability_level(total_score: float) -> str:
    """Xác định level năng lực dựa trên điểm tổng.

    Ngưỡng phân loại:
    - < 0.5  → "beginner"
    - 0.5-0.8 → "intermediate"
    - > 0.8  → "advanced"

    Args:
        total_score: Điểm tổng từ 0.0 đến 1.0.

    Returns:
        Một trong: "beginner", "intermediate", "advanced".

    Raises:
        ValueError: Nếu total_score nằm ngoài khoảng [0.0, 1.0].
    """
    pass


def identify_weak_topics(
    topic_scores: dict[str, float], threshold: float = 0.6
) -> list[str]:
    """Xác định các topic sinh viên còn yếu dựa trên ngưỡng điểm.

    Duyệt qua tất cả topic và điểm tương ứng,
    trả về danh sách topic có điểm dưới ngưỡng.

    Args:
        topic_scores: Dict mapping tên topic → điểm (0.0 đến 1.0).
        threshold: Topic có điểm dưới ngưỡng này được coi là yếu.
                   Mặc định 0.6 (60%).

    Returns:
        Danh sách tên topic cần ôn tập thêm, sắp xếp theo điểm tăng dần.
    """
    pass

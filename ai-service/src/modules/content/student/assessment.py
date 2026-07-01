from __future__ import annotations

from src.modules.content.models.schemas import AssessmentResult, Quiz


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
    if len(answers) != len(quiz.questions):
        raise ValueError(
            f"Số lượng answers ({len(answers)}) không khớp với số câu hỏi "
            f"trong quiz ({len(quiz.questions)})"
        )

    topic_correct: dict[str, int] = {}
    topic_total: dict[str, int] = {}
    correct_count = 0

    for question, answer_index in zip(quiz.questions, answers):
        topic_total[question.topic] = topic_total.get(question.topic, 0) + 1
        if answer_index == question.correct_index:
            correct_count += 1
            topic_correct[question.topic] = topic_correct.get(question.topic, 0) + 1

    total_score = correct_count / len(quiz.questions) if quiz.questions else 0.0
    topic_scores = {
        topic: topic_correct.get(topic, 0) / total
        for topic, total in topic_total.items()
    }

    return AssessmentResult(
        total_score=total_score,
        topic_scores=topic_scores,
        ability_level=determine_ability_level(total_score),
        weak_topics=identify_weak_topics(topic_scores),
    )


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
    if not 0.0 <= total_score <= 1.0:
        raise ValueError(
            f"total_score phải trong khoảng [0.0, 1.0], nhận được {total_score}"
        )

    if total_score < 0.5:
        return "beginner"
    if total_score <= 0.8:
        return "intermediate"
    return "advanced"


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
    weak = [
        (topic, score) for topic, score in topic_scores.items() if score < threshold
    ]
    weak.sort(key=lambda item: item[1])
    return [topic for topic, _ in weak]

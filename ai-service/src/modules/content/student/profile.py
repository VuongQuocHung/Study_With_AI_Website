from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from src.modules.content.models.schemas import AssessmentResult


class StudentProfile:
    """Lưu trạng thái học tập hiện tại của một sinh viên.

    Có thể serialize/deserialize ra file JSON để lưu giữa các phiên.

    Attributes:
        student_id: Định danh duy nhất.
        ability_level: "beginner" | "intermediate" | "advanced"
        weak_topics: Danh sách topic sinh viên còn yếu.
        study_history: Lịch sử các phiên học với topic, điểm, ngày.
    """

    def __init__(self, student_id: str) -> None:
        """Khởi tạo StudentProfile với thông tin mặc định.

        Mặc định: ability_level = "beginner", weak_topics rỗng,
        study_history rỗng.

        Args:
            student_id: Định danh duy nhất của sinh viên.
        """
        self.student_id = student_id
        self.ability_level: str = "beginner"
        self.weak_topics: list[str] = []
        self.study_history: list[dict] = []

    def update_from_assessment(self, result: AssessmentResult) -> None:
        """Cập nhật ability_level và weak_topics dựa trên kết quả bài đánh giá.

        Sử dụng total_score từ AssessmentResult để xác định ability_level mới.
        Cập nhật weak_topics từ danh sách trong result.

        Args:
            result: Kết quả đánh giá từ bài quiz.
        """
        self.ability_level = result.ability_level
        self.weak_topics = list(result.weak_topics)

    def get_ability_level(self) -> str:
        """Trả về level hiện tại: "beginner", "intermediate", hoặc "advanced".

        Returns:
            Chuỗi đại diện cho mức năng lực hiện tại.
        """
        return self.ability_level

    def get_weak_topics(self) -> list[str]:
        """Trả về danh sách topic cần ôn tập thêm.

        Returns:
            Danh sách tên các topic mà sinh viên còn yếu.
        """
        return list(self.weak_topics)

    def record_study_session(self, topic: str, score: float) -> None:
        """Ghi lại một phiên học vào lịch sử.

        Mỗi entry bao gồm: topic, score, và ngày ghi nhận.

        Args:
            topic: Chủ đề đã học trong phiên này.
            score: Điểm đạt được từ 0.0 đến 1.0.

        Raises:
            ValueError: Nếu score nằm ngoài khoảng [0.0, 1.0].
        """
        if not 0.0 <= score <= 1.0:
            raise ValueError(f"score phải trong khoảng [0.0, 1.0], nhận được {score}")

        self.study_history.append({
            "topic": topic,
            "score": score,
            "date": date.today().isoformat(),
        })

    def save(self, path: str) -> None:
        """Lưu profile ra file JSON.

        Serialize toàn bộ attributes (student_id, ability_level,
        weak_topics, study_history) thành JSON rồi ghi ra file.

        Args:
            path: Đường dẫn file JSON để lưu.
        """
        data = {
            "student_id": self.student_id,
            "ability_level": self.ability_level,
            "weak_topics": self.weak_topics,
            "study_history": self.study_history,
        }

        save_path = Path(path)
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    @classmethod
    def load(cls, path: str) -> StudentProfile:
        """Load profile từ file JSON và trả về instance StudentProfile.

        Đọc file JSON, parse các trường, và tạo StudentProfile mới
        với state đã được khôi phục.

        Args:
            path: Đường dẫn đến file JSON chứa profile đã lưu.

        Returns:
            Instance StudentProfile đã được khôi phục từ file.

        Raises:
            FileNotFoundError: Nếu file không tồn tại.
            ValueError: Nếu JSON không hợp lệ hoặc thiếu trường bắt buộc.
        """
        load_path = Path(path)
        if not load_path.is_file():
            raise FileNotFoundError(f"Profile file không tồn tại: {path}")

        try:
            data = json.loads(load_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"File JSON không hợp lệ: {path}") from exc

        try:
            profile = cls(data["student_id"])
        except KeyError as exc:
            raise ValueError(
                f"File thiếu trường bắt buộc 'student_id': {path}"
            ) from exc

        profile.ability_level = data.get("ability_level", "beginner")
        profile.weak_topics = data.get("weak_topics", [])
        profile.study_history = data.get("study_history", [])
        return profile

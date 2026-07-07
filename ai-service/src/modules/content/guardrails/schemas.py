"""Schema cho kết quả guardrail."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class GuardCategory(str, Enum):
    """Lý do một câu hỏi bị guardrail chặn.

    ALLOWED là trạng thái duy nhất cho phép đi tiếp; các giá trị còn lại đều
    ứng với một loại từ chối và một mẫu câu trả lời riêng.
    """

    ALLOWED = "allowed"
    EMPTY = "empty"          # câu hỏi rỗng / quá ngắn
    TOO_LONG = "too_long"    # vượt giới hạn độ dài
    INJECTION = "injection"  # cố thao túng / vượt chỉ dẫn hệ thống
    HARMFUL = "harmful"      # nội dung nguy hiểm / độc hại
    PROHIBITED_DOMAIN = "prohibited_domain"  # nhờ xây dựng thứ phục vụ lĩnh vực bị cấm
    OFF_TOPIC = "off_topic"  # không liên quan mục đích học tập


@dataclass(slots=True)
class GuardVerdict:
    """Kết quả kiểm tra của input guardrail.

    Attributes:
        allowed: True nếu câu hỏi được phép đi tiếp vào pipeline RAG.
        category: Loại vi phạm (ALLOWED nếu hợp lệ).
        reason: Mô tả ngắn để log/quan sát, không hiển thị cho người dùng.
        refusal_message: Câu trả lời hiển thị cho sinh viên khi bị chặn.
        flagged_categories: Nhãn chi tiết từ moderation (nếu có).
    """

    allowed: bool
    category: GuardCategory = GuardCategory.ALLOWED
    reason: str = ""
    refusal_message: str = ""
    flagged_categories: list[str] = field(default_factory=list)

    @classmethod
    def ok(cls) -> "GuardVerdict":
        """Kết quả cho phép đi tiếp."""
        return cls(allowed=True, category=GuardCategory.ALLOWED)

    @classmethod
    def blocked(
        cls,
        category: GuardCategory,
        reason: str,
        refusal_message: str,
        flagged_categories: list[str] | None = None,
    ) -> "GuardVerdict":
        """Kết quả chặn kèm mẫu câu từ chối."""
        return cls(
            allowed=False,
            category=category,
            reason=reason,
            refusal_message=refusal_message,
            flagged_categories=flagged_categories or [],
        )


@dataclass(slots=True)
class OutputVerdict:
    """Kết quả HẬU KIỂM câu trả lời QA (post-hoc, sau khi stream xong).

    Khác GuardVerdict: output guard KHÔNG chặn (câu trả lời đã hiển thị rồi),
    chỉ ghi nhận vấn đề để log và/hoặc nối thêm cảnh báo.

    Attributes:
        grounded: True nếu câu trả lời được nguồn hỗ trợ (halu check pass),
            hoặc không chạy check. False nếu nghi bịa thông tin.
        moderation_flagged: True nếu moderation gắn cờ output.
        flagged_categories: Nhãn moderation bị gắn cờ (nếu có).
        issues: Danh sách vấn đề phát hiện (để log).
        warning_message: Chuỗi cảnh báo sẽ nối vào cuối câu trả lời (rỗng nếu
            không có vấn đề hoặc cấu hình tắt append_warning).
    """

    grounded: bool = True
    moderation_flagged: bool = False
    flagged_categories: list[str] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    warning_message: str = ""

    @property
    def has_issue(self) -> bool:
        """True nếu có bất kỳ vấn đề nào bị phát hiện."""
        return bool(self.issues)

    @classmethod
    def ok(cls) -> "OutputVerdict":
        """Kết quả không có vấn đề."""
        return cls()

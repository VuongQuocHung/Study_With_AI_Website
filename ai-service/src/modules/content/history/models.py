from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

ChatRole = Literal["user", "assistant"]


@dataclass(frozen=True)
class ChatMessage:
    """Một message đã lưu trong một session hội thoại."""

    role: ChatRole
    content: str
    created_at: datetime | None = None
    is_complete: bool = True

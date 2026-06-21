"""Registry tracker BKT dùng chung giữa các router (bkt, assessment...).

Tách riêng khỏi bkt_router để assessment_router cũng có thể cập nhật
mastery của cùng một sinh viên sau khi nộp bài đánh giá năng lực.
"""

from src.modules.bkt.tracker import StudentTracker

# In-memory student trackers (replace with DB in production)
_trackers: dict[str, StudentTracker] = {}


def get_tracker(student_id: str) -> StudentTracker:
    if student_id not in _trackers:
        _trackers[student_id] = StudentTracker(student_id)
    return _trackers[student_id]

"""BKT Tracker — Multi-skill knowledge tracking for a student."""

from typing import Dict, Optional
from src.modules.bkt.model import BKTModel, BKTParams, SkillState


# ── Default BKT params per subject/skill type ──
DEFAULT_PARAMS: Dict[str, BKTParams] = {
    "default": BKTParams(p_init=0.1, p_learn=0.2, p_guess=0.25, p_slip=0.1),
    "sql": BKTParams(p_init=0.15, p_learn=0.25, p_guess=0.25, p_slip=0.08),
    "algorithm": BKTParams(p_init=0.05, p_learn=0.15, p_guess=0.2, p_slip=0.12),
    "network": BKTParams(p_init=0.1, p_learn=0.2, p_guess=0.25, p_slip=0.1),
    "os": BKTParams(p_init=0.1, p_learn=0.18, p_guess=0.25, p_slip=0.1),
}


class StudentTracker:
    """Track knowledge states for all skills of a student.

    Manages multiple SkillStates and their BKT models.
    """

    def __init__(self, student_id: str):
        self.student_id = student_id
        self._skills: Dict[str, SkillState] = {}
        self._models: Dict[str, BKTModel] = {}

    def get_skill(self, skill_id: str) -> SkillState:
        """Get or create a skill state."""
        if skill_id not in self._skills:
            self._skills[skill_id] = SkillState(skill_id=skill_id)
            # Choose params based on skill category
            category = self._categorize_skill(skill_id)
            params = DEFAULT_PARAMS.get(category, DEFAULT_PARAMS["default"])
            self._models[skill_id] = BKTModel(params)
        return self._skills[skill_id]

    def record_response(self, skill_id: str, is_correct: bool) -> SkillState:
        """Record a student response and update mastery.

        Args:
            skill_id: Which skill this response belongs to
            is_correct: Whether the response was correct

        Returns:
            Updated SkillState
        """
        state = self.get_skill(skill_id)
        model = self._models[skill_id]
        return model.update(state, is_correct)

    def get_all_mastery(self) -> Dict[str, dict]:
        """Get mastery summary for all tracked skills."""
        result = {}
        for skill_id, state in self._skills.items():
            model = self._models[skill_id]
            result[skill_id] = {
                "p_mastery": round(state.p_mastery, 4),
                "level": model.mastery_level(state),
                "is_mastered": model.is_mastered(state),
                "attempts": state.attempts,
                "accuracy": round(state.correct / max(state.attempts, 1), 3),
                "predict_correct": round(model.predict_correct(state), 4),
            }
        return result

    def get_weak_skills(self, threshold: float = 0.4) -> list[str]:
        """Get list of skills below mastery threshold."""
        return [
            skill_id
            for skill_id, state in self._skills.items()
            if state.p_mastery < threshold
        ]

    def get_priority_review(self, n: int = 5) -> list[dict]:
        """Get top-N skills that need review most urgently.

        Sorted by P(mastery) ascending (weakest first).
        """
        skills = [
            {
                "skill_id": sid,
                "p_mastery": round(state.p_mastery, 4),
                "level": self._models[sid].mastery_level(state),
                "attempts": state.attempts,
            }
            for sid, state in self._skills.items()
            if not self._models[sid].is_mastered(state)
        ]
        skills.sort(key=lambda x: x["p_mastery"])
        return skills[:n]

    @staticmethod
    def _categorize_skill(skill_id: str) -> str:
        """Map skill_id to a parameter category."""
        lower = skill_id.lower()
        if any(k in lower for k in ["sql", "join", "query", "database", "db"]):
            return "sql"
        elif any(k in lower for k in ["sort", "search", "tree", "graph", "algorithm"]):
            return "algorithm"
        elif any(k in lower for k in ["tcp", "udp", "osi", "network", "ip"]):
            return "network"
        elif any(k in lower for k in ["process", "thread", "memory", "os", "deadlock"]):
            return "os"
        return "default"

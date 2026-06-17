"""BKT Model — Bayesian Knowledge Tracing.

Theo dõi xác suất thành thạo P(L) của sinh viên cho từng kỹ năng,
cập nhật Bayesian sau mỗi lần trả lời câu hỏi.

4 tham số BKT cho mỗi kỹ năng:
- P(L₀): Xác suất đã biết ban đầu (prior)
- P(T):  Xác suất học được sau mỗi lần thực hành (transition)
- P(G):  Xác suất đoán đúng dù chưa biết (guess)
- P(S):  Xác suất trả lời sai dù đã biết (slip)
"""

from dataclasses import dataclass, field
from typing import List


@dataclass
class BKTParams:
    """Parameters for one skill in BKT model."""
    p_init: float = 0.1    # P(L₀) — prior knowledge
    p_learn: float = 0.2   # P(T)  — learning/transition rate
    p_guess: float = 0.25  # P(G)  — guessing probability
    p_slip: float = 0.1    # P(S)  — slip probability

    def __post_init__(self):
        """Clamp all parameters to valid range [0, 1]."""
        self.p_init = max(0.0, min(1.0, self.p_init))
        self.p_learn = max(0.0, min(1.0, self.p_learn))
        self.p_guess = max(0.0, min(1.0, self.p_guess))
        self.p_slip = max(0.0, min(1.0, self.p_slip))


@dataclass
class SkillState:
    """Current BKT state for a student-skill pair."""
    skill_id: str
    p_mastery: float = 0.1   # Current P(L_t)
    attempts: int = 0
    correct: int = 0
    history: List[bool] = field(default_factory=list)


class BKTModel:
    """Bayesian Knowledge Tracing model.

    Tracks mastery probability for each skill independently.
    Updates P(L) after each student response using Bayesian inference.

    Formulas:
        P(L_t | correct) = P(L_t) * (1 - P(S)) / P(correct)
        P(L_t | wrong)   = P(L_t) * P(S) / P(wrong)
        P(L_{t+1})       = P(L_t | obs) + (1 - P(L_t | obs)) * P(T)
    """

    def __init__(self, params: BKTParams | None = None):
        self.params = params or BKTParams()

    def update(self, state: SkillState, is_correct: bool) -> SkillState:
        """Update mastery probability after one observation.

        Args:
            state: Current skill state with P(L_t)
            is_correct: Whether the student answered correctly

        Returns:
            Updated SkillState with new P(L_{t+1})
        """
        p_l = state.p_mastery
        p_g = self.params.p_guess
        p_s = self.params.p_slip
        p_t = self.params.p_learn

        # ── Step 1: Posterior update (Bayes' rule) ──
        if is_correct:
            # P(correct) = P(L)*P(¬S) + P(¬L)*P(G)
            p_correct = p_l * (1 - p_s) + (1 - p_l) * p_g
            # P(L | correct) = P(L)*P(¬S) / P(correct)
            p_l_given_obs = (p_l * (1 - p_s)) / max(p_correct, 1e-10)
        else:
            # P(wrong) = P(L)*P(S) + P(¬L)*P(¬G)
            p_wrong = p_l * p_s + (1 - p_l) * (1 - p_g)
            # P(L | wrong) = P(L)*P(S) / P(wrong)
            p_l_given_obs = (p_l * p_s) / max(p_wrong, 1e-10)

        # ── Step 2: Transition (learning) ──
        # P(L_{t+1}) = P(L|obs) + P(¬L|obs) * P(T)
        p_l_new = p_l_given_obs + (1 - p_l_given_obs) * p_t

        # Clamp to [0, 1]
        p_l_new = max(0.0, min(1.0, p_l_new))

        # Update state
        state.p_mastery = p_l_new
        state.attempts += 1
        state.correct += int(is_correct)
        state.history.append(is_correct)

        return state

    def update_sequence(self, state: SkillState, responses: List[bool]) -> SkillState:
        """Update mastery after a sequence of responses.

        Args:
            state: Initial skill state
            responses: List of correct/incorrect responses

        Returns:
            Updated SkillState after all responses
        """
        for is_correct in responses:
            state = self.update(state, is_correct)
        return state

    def predict_correct(self, state: SkillState) -> float:
        """Predict probability of correct response on next attempt.

        P(correct_next) = P(L) * (1 - P(S)) + (1 - P(L)) * P(G)
        """
        p_l = state.p_mastery
        p_g = self.params.p_guess
        p_s = self.params.p_slip
        return p_l * (1 - p_s) + (1 - p_l) * p_g

    def is_mastered(self, state: SkillState, threshold: float = 0.95) -> bool:
        """Check if skill is considered mastered.

        Args:
            state: Current skill state
            threshold: Mastery threshold (default: 0.95)

        Returns:
            True if P(L) >= threshold
        """
        return state.p_mastery >= threshold

    def mastery_level(self, state: SkillState) -> str:
        """Categorize mastery into human-readable levels."""
        p = state.p_mastery
        if p >= 0.95:
            return "Thành thạo"
        elif p >= 0.7:
            return "Tốt"
        elif p >= 0.4:
            return "Trung bình"
        else:
            return "Yếu"

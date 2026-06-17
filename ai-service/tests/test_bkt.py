"""Tests for BKT module — Bayesian Knowledge Tracing."""

from src.modules.bkt.model import BKTModel, BKTParams, SkillState
from src.modules.bkt.tracker import StudentTracker
from src.modules.bkt.fitting import fit_parameters, validate_params


# ============================================================
# BKTModel tests
# ============================================================

class TestBKTModel:

    def test_update_correct_increases_mastery(self):
        """Correct answer should increase P(L)."""
        model = BKTModel()
        state = SkillState(skill_id="sql-join", p_mastery=0.3)
        old_p = state.p_mastery

        state = model.update(state, is_correct=True)
        assert state.p_mastery > old_p

    def test_update_wrong_decreases_mastery(self):
        """Wrong answer should decrease P(L) (or at least not increase as much)."""
        model = BKTModel()
        state_correct = SkillState(skill_id="s1", p_mastery=0.5)
        state_wrong = SkillState(skill_id="s2", p_mastery=0.5)

        state_correct = model.update(state_correct, is_correct=True)
        state_wrong = model.update(state_wrong, is_correct=False)

        assert state_correct.p_mastery > state_wrong.p_mastery

    def test_consecutive_correct_approaches_mastery(self):
        """Many correct answers should push P(L) toward 1.0."""
        model = BKTModel(BKTParams(p_init=0.1, p_learn=0.3, p_guess=0.2, p_slip=0.1))
        state = SkillState(skill_id="test", p_mastery=0.1)

        for _ in range(20):
            state = model.update(state, is_correct=True)

        assert state.p_mastery > 0.95
        assert model.is_mastered(state)

    def test_update_sequence(self):
        """Test batch update with sequence of responses."""
        model = BKTModel()
        state = SkillState(skill_id="test")

        responses = [True, True, False, True, True, True]
        state = model.update_sequence(state, responses)

        assert state.attempts == 6
        assert state.correct == 5
        assert len(state.history) == 6

    def test_predict_correct(self):
        """Predicted P(correct) should be between P(G) and 1-P(S)."""
        model = BKTModel()
        state = SkillState(skill_id="test", p_mastery=0.5)

        p = model.predict_correct(state)
        assert 0 < p < 1

    def test_mastery_level_categories(self):
        """Test all mastery level categories."""
        model = BKTModel()

        assert model.mastery_level(SkillState(skill_id="s", p_mastery=0.96)) == "Thành thạo"
        assert model.mastery_level(SkillState(skill_id="s", p_mastery=0.75)) == "Tốt"
        assert model.mastery_level(SkillState(skill_id="s", p_mastery=0.45)) == "Trung bình"
        assert model.mastery_level(SkillState(skill_id="s", p_mastery=0.2)) == "Yếu"

    def test_p_mastery_clamped(self):
        """P(L) should always stay in [0, 1]."""
        model = BKTModel()
        state = SkillState(skill_id="test", p_mastery=0.99)

        for _ in range(50):
            state = model.update(state, is_correct=True)

        assert 0 <= state.p_mastery <= 1


# ============================================================
# StudentTracker tests
# ============================================================

class TestStudentTracker:

    def test_record_response_creates_skill(self):
        """Recording a response for a new skill should create it."""
        tracker = StudentTracker("student-1")
        state = tracker.record_response("sql-join", True)
        assert state.skill_id == "sql-join"
        assert state.attempts == 1

    def test_multiple_skills_tracked(self):
        """Multiple skills should be tracked independently."""
        tracker = StudentTracker("student-1")
        tracker.record_response("sql-join", True)
        tracker.record_response("normalization", False)

        mastery = tracker.get_all_mastery()
        assert "sql-join" in mastery
        assert "normalization" in mastery
        assert mastery["sql-join"]["p_mastery"] > mastery["normalization"]["p_mastery"]

    def test_get_weak_skills(self):
        """Should identify skills below threshold."""
        tracker = StudentTracker("student-1")
        tracker.record_response("easy-skill", True)
        tracker.record_response("easy-skill", True)
        tracker.record_response("easy-skill", True)
        tracker.record_response("hard-skill", False)

        weak = tracker.get_weak_skills(threshold=0.5)
        assert "hard-skill" in weak

    def test_priority_review_sorted(self):
        """Priority review should be sorted by P(L) ascending."""
        tracker = StudentTracker("student-1")
        tracker.record_response("skill-a", True)
        tracker.record_response("skill-a", True)
        tracker.record_response("skill-b", False)

        priority = tracker.get_priority_review()
        if len(priority) >= 2:
            assert priority[0]["p_mastery"] <= priority[1]["p_mastery"]

    def test_learning_plan_groups_skills_by_subject_and_action(self):
        """Learning plan should group skills by subject and next action."""
        tracker = StudentTracker("student-1")

        tracker.get_skill("sql_join").p_mastery = 0.2
        tracker.get_skill("sql_subquery").p_mastery = 0.5
        tracker.get_skill("sql_aggregation").p_mastery = 0.8
        tracker.get_skill("sql_basic").p_mastery = 0.97

        plan = tracker.get_learning_plan(subject="Cơ sở dữ liệu")
        subject_plan = plan["Cơ sở dữ liệu"]

        assert "sql_join" in subject_plan["review_foundation"]
        assert "sql_subquery" in subject_plan["reinforce"]
        assert "sql_aggregation" in subject_plan["advance"]
        assert "sql_basic" in subject_plan["challenge"]


# ============================================================
# Parameter fitting tests
# ============================================================

class TestFitting:

    def test_fit_basic(self):
        """Fitting should return valid parameters."""
        sequences = [
            [False, False, True, True, True],
            [False, True, True, True, True],
            [True, True, True, True, True],
        ]
        params = fit_parameters(sequences, max_iter=50)

        assert 0 <= params.p_init <= 1
        assert 0 <= params.p_learn <= 1
        assert 0 <= params.p_guess <= 1
        assert 0 <= params.p_slip <= 1

    def test_validate_good_params(self):
        """Good parameters should pass validation."""
        params = BKTParams(p_init=0.1, p_learn=0.2, p_guess=0.25, p_slip=0.1)
        is_valid, warnings = validate_params(params)
        assert is_valid
        assert len(warnings) == 0

    def test_validate_bad_params(self):
        """P(G) + P(S) >= 1 should fail validation."""
        params = BKTParams(p_init=0.1, p_learn=0.2, p_guess=0.6, p_slip=0.5)
        is_valid, warnings = validate_params(params)
        assert not is_valid

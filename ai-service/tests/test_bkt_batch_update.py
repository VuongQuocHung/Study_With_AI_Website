from src.modules.bkt.model import (
    BKTParams,
    mastery_level_for,
    update_p_know,
    update_p_know_batch,
)
from src.modules.bkt.tracker import BKTAttemptProcessor


def test_batch_update_is_order_independent_for_same_attempt() -> None:
    params = BKTParams(p_init=0.15, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    correct_first = [True] + [False] * 14
    correct_last = [False] * 14 + [True]

    assert update_p_know_batch(0.15, correct_first, params) == update_p_know_batch(
        0.15,
        correct_last,
        params,
    )


def test_low_accuracy_guardrail_blocks_one_of_fifteen_mastery_jump() -> None:
    params = BKTParams(p_init=0.15, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    candidate = update_p_know_batch(0.15, [False] * 14 + [True], params)

    adjusted, guardrail_applied = BKTAttemptProcessor._apply_attempt_guardrails(
        previous_p_know=0.15,
        candidate_p_know=candidate,
        attempt_accuracy=1 / 15,
    )

    assert candidate > 0.15
    assert adjusted == 0.15
    assert guardrail_applied is True


def test_guardrail_allows_only_one_mastery_level_gain_per_attempt() -> None:
    params = BKTParams(p_init=0.15, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    candidate = update_p_know_batch(0.15, [True] * 11 + [False] * 4, params)

    adjusted, guardrail_applied = BKTAttemptProcessor._apply_attempt_guardrails(
        previous_p_know=0.15,
        candidate_p_know=candidate,
        attempt_accuracy=11 / 15,
    )

    assert mastery_level_for(candidate) == "excellent"
    assert mastery_level_for(adjusted) == "average"
    assert adjusted < 0.6
    assert guardrail_applied is True


def test_one_level_gain_cap_moves_average_to_good_at_most() -> None:
    params = BKTParams(p_init=0.5, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    candidate = update_p_know_batch(0.5, [True] * 11 + [False] * 4, params)

    adjusted, guardrail_applied = BKTAttemptProcessor._apply_attempt_guardrails(
        previous_p_know=0.5,
        candidate_p_know=candidate,
        attempt_accuracy=11 / 15,
    )

    assert mastery_level_for(candidate) == "excellent"
    assert mastery_level_for(adjusted) == "good"
    assert adjusted < 0.75
    assert guardrail_applied is True


def test_same_day_repeat_cannot_increase_mastery_level_again() -> None:
    params = BKTParams(p_init=0.5, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    candidate = update_p_know_batch(0.5, [True] * 11 + [False] * 4, params)

    adjusted, guardrail_applied = BKTAttemptProcessor._apply_attempt_guardrails(
        previous_p_know=0.5,
        candidate_p_know=candidate,
        attempt_accuracy=11 / 15,
        last_level_increase_date="2026-07-10",
        attempt_date="2026-07-10",
    )

    assert mastery_level_for(candidate) == "excellent"
    assert mastery_level_for(adjusted) == "average"
    assert adjusted < 0.6
    assert guardrail_applied is True


def test_next_day_repeat_can_increase_one_more_mastery_level() -> None:
    params = BKTParams(p_init=0.5, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    candidate = update_p_know_batch(0.5, [True] * 11 + [False] * 4, params)

    adjusted, guardrail_applied = BKTAttemptProcessor._apply_attempt_guardrails(
        previous_p_know=0.5,
        candidate_p_know=candidate,
        attempt_accuracy=11 / 15,
        last_level_increase_date="2026-07-10",
        attempt_date="2026-07-11",
    )

    assert mastery_level_for(candidate) == "excellent"
    assert mastery_level_for(adjusted) == "good"
    assert adjusted < 0.75
    assert guardrail_applied is True


def test_same_day_repeat_can_still_decrease_mastery_level() -> None:
    params = BKTParams(p_init=0.7, p_transit=0.2, p_slip=0.1, p_guess=0.25)
    candidate = update_p_know_batch(0.7, [False] * 15, params)

    adjusted, guardrail_applied = BKTAttemptProcessor._apply_attempt_guardrails(
        previous_p_know=0.7,
        candidate_p_know=candidate,
        attempt_accuracy=0,
        last_level_increase_date="2026-07-10",
        attempt_date="2026-07-10",
    )

    assert candidate < 0.7
    assert adjusted == candidate
    assert guardrail_applied is False


def test_sequential_update_still_shows_the_old_order_sensitive_failure_mode() -> None:
    params = BKTParams(p_init=0.15, p_transit=0.2, p_slip=0.1, p_guess=0.25)

    p_correct_first = 0.15
    for observation in [True] + [False] * 14:
        p_correct_first = update_p_know(p_correct_first, observation, params)

    p_correct_last = 0.15
    for observation in [False] * 14 + [True]:
        p_correct_last = update_p_know(p_correct_last, observation, params)

    assert p_correct_last > 0.6
    assert p_correct_last > p_correct_first

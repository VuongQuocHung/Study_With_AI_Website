from src.modules.bkt.model import BKTParams, update_p_know, update_p_know_batch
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

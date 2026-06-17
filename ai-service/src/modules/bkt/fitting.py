"""BKT Parameter Fitting — Learn optimal BKT parameters from data.

Sử dụng Expectation-Maximization (EM) algorithm để fit
P(L₀), P(T), P(G), P(S) từ dữ liệu lịch sử trả lời.
"""

from typing import List, Tuple
from src.modules.bkt.model import BKTParams, BKTModel, SkillState


def fit_parameters(
    response_sequences: List[List[bool]],
    max_iter: int = 100,
    tol: float = 1e-4,
) -> BKTParams:
    """Fit BKT parameters using EM algorithm.

    Args:
        response_sequences: List of student response sequences
            Each sequence is a list of bool (correct/incorrect)
        max_iter: Maximum EM iterations
        tol: Convergence tolerance

    Returns:
        Fitted BKTParams
    """
    # Initial parameter guess
    params = BKTParams(p_init=0.1, p_learn=0.2, p_guess=0.25, p_slip=0.1)

    for iteration in range(max_iter):
        old_params = BKTParams(
            p_init=params.p_init,
            p_learn=params.p_learn,
            p_guess=params.p_guess,
            p_slip=params.p_slip,
        )

        # ── E-step: compute expected latent states ──
        sum_init_known = 0.0
        sum_transition = 0.0
        sum_transition_opp = 0.0  # opportunities for transition
        sum_guess = 0.0
        sum_guess_opp = 0.0
        sum_slip = 0.0
        sum_slip_opp = 0.0
        n_sequences = len(response_sequences)

        for responses in response_sequences:
            if len(responses) == 0:
                continue

            # Forward pass: compute P(L_t) at each step
            p_l = params.p_init
            p_ls: List[float] = [p_l]

            for obs in responses:
                # Posterior
                if obs:
                    p_correct = p_l * (1 - params.p_slip) + (1 - p_l) * params.p_guess
                    p_l_post = (p_l * (1 - params.p_slip)) / max(p_correct, 1e-10)
                else:
                    p_wrong = p_l * params.p_slip + (1 - p_l) * (1 - params.p_guess)
                    p_l_post = (p_l * params.p_slip) / max(p_wrong, 1e-10)

                # Transition
                p_l = p_l_post + (1 - p_l_post) * params.p_learn
                p_ls.append(p_l)

            # ── Accumulate sufficient statistics ──
            sum_init_known += p_ls[0]

            for t, obs in enumerate(responses):
                p_l_t = p_ls[t]
                p_not_l_t = 1 - p_l_t

                # Guess stats (correct when not knowing)
                if obs:
                    sum_guess += p_not_l_t * params.p_guess
                sum_guess_opp += p_not_l_t

                # Slip stats (wrong when knowing)
                if not obs:
                    sum_slip += p_l_t * params.p_slip
                sum_slip_opp += p_l_t

                # Transition stats
                if t < len(responses) - 1:
                    sum_transition += p_not_l_t * params.p_learn
                    sum_transition_opp += p_not_l_t

        # ── M-step: update parameters ──
        if n_sequences > 0:
            params.p_init = sum_init_known / n_sequences

        if sum_guess_opp > 1e-10:
            params.p_guess = sum_guess / sum_guess_opp

        if sum_slip_opp > 1e-10:
            params.p_slip = sum_slip / sum_slip_opp

        if sum_transition_opp > 1e-10:
            params.p_learn = sum_transition / sum_transition_opp

        # Clamp parameters
        params.__post_init__()

        # ── Check convergence ──
        delta = (
            abs(params.p_init - old_params.p_init)
            + abs(params.p_learn - old_params.p_learn)
            + abs(params.p_guess - old_params.p_guess)
            + abs(params.p_slip - old_params.p_slip)
        )
        if delta < tol:
            break

    return params


def validate_params(params: BKTParams) -> Tuple[bool, List[str]]:
    """Validate BKT parameter constraints.

    Key constraint: P(G) + P(S) < 1
    (identifiability condition)

    Returns:
        (is_valid, list of warning messages)
    """
    warnings = []

    if params.p_guess + params.p_slip >= 1.0:
        warnings.append("P(G) + P(S) >= 1: model is not identifiable")

    if params.p_guess > 0.5:
        warnings.append(f"P(G) = {params.p_guess:.2f} is unusually high (> 0.5)")

    if params.p_slip > 0.4:
        warnings.append(f"P(S) = {params.p_slip:.2f} is unusually high (> 0.4)")

    if params.p_learn < 0.01:
        warnings.append(f"P(T) = {params.p_learn:.3f} is very low — students may not be learning")

    return len(warnings) == 0, warnings

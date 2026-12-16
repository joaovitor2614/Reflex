"""Deterministic tie without an LLM: bulk shift, then all DTW points at once."""

from app.well_tie import adjust, model
from app.well_tie.types import Evaluation, TieInputs, TieState


def run_baseline(
    inputs: TieInputs, limits: adjust.Limits | None = None
) -> tuple[TieState, Evaluation]:
    limits = limits or adjust.Limits()
    state = TieState()
    evaluation = model.evaluate(inputs, state)

    shift, _ = adjust.suggest_bulk_shift(inputs, evaluation, state, limits)
    candidate = adjust.shift_bulk(state, shift)
    result = model.evaluate(inputs, candidate)
    if result.metrics.correlation > evaluation.metrics.correlation:
        state, evaluation = candidate, result

    candidate = state
    for time, delta in adjust.suggest_tie_points(inputs, evaluation, max_points=5):
        attempt = adjust.add_tie_point(inputs, candidate, time, delta)
        if adjust.violation(inputs, attempt, limits) is None:
            candidate = attempt
    result = model.evaluate(inputs, candidate)
    if result.metrics.correlation > evaluation.metrics.correlation:
        state, evaluation = candidate, result
    return state, evaluation

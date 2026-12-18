from typing import Any

import pytest

from app.agent.config import Config, Event
from app.agent.graph import run_agent
from app.agent.session import TieSession
from app.repositories.datasets import DatasetRepository
from app.well_tie import adjust, model
from app.well_tie.config import Limits, TieInputs, TieState, Top
from tests.conftest import FakeChat, range_script


def run(
    inputs: TieInputs, script: list[Any], config: Config | None = None
) -> tuple[TieSession, list[Event]]:
    events: list[Event] = []
    session = TieSession(inputs, events.append, config or Config(target_correlation=0.99))
    run_agent(session, FakeChat(script), lambda: False)
    return session, events


def best_shift(inputs: TieInputs) -> float:
    evaluation = model.evaluate(inputs, TieState())
    return adjust.suggest_bulk_shift(inputs, evaluation, TieState(), Limits())[0]


def types(events: list[Event]) -> list[str]:
    return [e["type"] for e in events]


def statuses(events: list[Event]) -> list[str]:
    return [e["status"] for e in events if e["type"] == "iteration"]


def test_keeps_improvements_reverts_the_rest_and_blocks_violations(inputs: TieInputs) -> None:
    shift = best_shift(inputs)

    session, events = run(
        inputs,
        [
            *range_script(inputs),
            ("suggest_bulk_shift", {}),
            ("apply_bulk_shift", {"shift_ms": shift}),
            ("apply_bulk_shift", {"shift_ms": 40}),
            ("apply_bulk_shift", {"shift_ms": 500}),
        ],
    )

    assert statuses(events) == ["kept", "reverted", "blocked"]
    assert session.state.shift_ms == shift
    assert session.status == "finished"
    assert events[0]["type"] == "started"
    assert events[-1]["type"] == "finished"


def test_stops_when_the_target_is_met(inputs: TieInputs) -> None:
    session, _ = run(
        inputs,
        [*range_script(inputs), ("apply_bulk_shift", {"shift_ms": best_shift(inputs)})],
        Config(target_correlation=0.3),
    )

    assert session.status == "target_met"


def test_stops_after_repeated_invalid_calls(inputs: TieInputs) -> None:
    session, events = run(inputs, [None, ("warp_time", {}), ("apply_bulk_shift", {})])

    assert session.status == "failed"
    assert [e["type"] for e in events].count("warning") == 3
    assert session.state == TieState()


def test_user_stop(inputs: TieInputs) -> None:
    session = TieSession(inputs, lambda _: None)
    run_agent(session, FakeChat([("suggest_bulk_shift", {})]), lambda: True)

    assert session.status == "stopped"


def test_the_choice_is_shown_before_it_is_tested_and_decided(inputs: TieInputs) -> None:
    _, events = run(
        inputs,
        [
            *range_script(inputs),
            ("apply_bulk_shift", {"shift_ms": 24, "reason": "lag"}),
            ("finish", {}),
        ],
    )

    first = types(events).index("candidate") - 1
    assert events[first]["name"] == "apply_bulk_shift"
    assert types(events)[first - 1] == "thinking"
    assert types(events)[first : first + 3] == ["proposal", "candidate", "iteration"]
    candidate, iteration = events[first + 1], events[first + 2]
    assert candidate["label"] == iteration["action"]
    assert iteration["status"] == "kept"
    assert candidate["view"]["metrics"]["correlation"] == pytest.approx(
        iteration["metrics_after"]["correlation"], abs=1e-3
    )
    assert iteration["stalled"] == 0


def test_a_blocked_change_has_no_candidate_and_counts_as_stalled(inputs: TieInputs) -> None:
    _, events = run(
        inputs, [*range_script(inputs), ("apply_bulk_shift", {"shift_ms": 5000}), ("finish", {})]
    )

    assert "candidate" not in types(events)
    assert [e["stalled"] for e in events if e["type"] == "iteration"] == [1]


def test_nothing_works_before_the_range_is_chosen(inputs: TieInputs) -> None:
    session, events = run(inputs, [("apply_bulk_shift", {"shift_ms": 10})] * 3)

    assert session.status == "failed"
    assert session.state == TieState()
    assert "range" in [e["message"] for e in events if e["type"] == "warning"][0]


def test_the_range_is_chosen_once_and_limits_the_metrics(inputs: TieInputs) -> None:
    session, events = run(inputs, [*range_script(inputs), ("finish", {})])

    chosen = next(e for e in events if e["type"] == "range")
    assert session.inputs.window_ms == (chosen["top_ms"], chosen["bottom_ms"])
    assert model.window_limits(session.inputs) == (chosen["top_ms"], chosen["bottom_ms"])
    assert chosen["view"]["window_ms"] == [chosen["top_ms"], chosen["bottom_ms"]]
    assert session.metrics() == chosen["metrics"]
    assert session.metrics() != model.evaluate(inputs, TieState()).metrics.__dict__
    assert "error" in session.execute(
        "set_tie_range", {"top_ms": 500, "bottom_ms": 1200, "reason": "x"}
    )


def test_a_range_the_code_does_not_accept_is_refused(inputs: TieInputs) -> None:
    session = TieSession(inputs, lambda _: None)

    answer = session.execute("set_tie_range", {"top_ms": 700, "bottom_ms": 800, "reason": "x"})

    assert "at least" in answer["error"]
    assert not session.range_set


def test_without_a_trustworthy_stretch_the_default_window_is_used(
    repository: DatasetRepository,
) -> None:
    noisy = repository.tie_inputs(
        "WELL-02", "DT_NOISY", "RHOB", "field", "ricker25_rot30", "synthetic"
    )

    session, events = run(noisy, [("suggest_tie_range", {}), ("finish", {})])

    warning = next(e for e in events if e["type"] == "warning")
    assert "default window" in warning["message"]
    chosen = next(e for e in events if e["type"] == "range")
    assert (chosen["top_ms"], chosen["bottom_ms"]) == model.window_limits(noisy)
    assert session.range_set


def test_a_top_is_kept_or_undone_like_any_change_and_reports_itself(inputs: TieInputs) -> None:
    session, events = run(inputs, range_script(inputs))
    start, end = model.window_limits(session.inputs)
    middle = round((start + end) / 2)

    answer = session.execute(
        "set_top", {"well_ms": middle, "seismic_ms": middle + 4, "reason": "x"}
    )

    iteration = [e for e in events if e["type"] == "iteration"][-1]
    assert iteration["top"] == {"well_ms": middle, "seismic_ms": middle + 4, "iteration": 1}
    assert iteration["action"] == f"Top {middle} \u2192 {middle + 4} ms"
    candidate = [e for e in events if e["type"] == "candidate"][-1]
    assert candidate["view"]["tops"] == [iteration["top"]]
    assert answer["status"] == iteration["status"]
    assert session.state.tops == (
        (Top(middle, middle + 4, 1),) if answer["status"] == "kept" else ()
    )


def test_a_top_that_stretches_too_much_is_blocked(inputs: TieInputs) -> None:
    session, events = run(inputs, range_script(inputs))
    start, end = model.window_limits(session.inputs)
    middle = round((start + end) / 2)

    answer = session.execute(
        "set_top", {"well_ms": middle, "seismic_ms": middle + 80, "reason": "x"}
    )

    assert answer["status"] == "blocked"
    assert session.state.tops == ()
    assert [e for e in events if e["type"] == "iteration"][-1]["view"] is None


def test_a_top_outside_the_range_is_refused(inputs: TieInputs) -> None:
    session, _ = run(inputs, range_script(inputs))
    start, _ = model.window_limits(session.inputs)

    answer = session.execute("set_top", {"well_ms": start - 50, "seismic_ms": start, "reason": "x"})

    assert "between" in answer["error"]
    assert session.state.tops == ()


def test_suggested_points_carry_the_seismic_time_for_set_top(inputs: TieInputs) -> None:
    session, events = run(
        inputs, [*range_script(inputs), ("suggest_tie_points", {"max_points": 3})]
    )

    points = next(e for e in events if e["type"] == "tool" and e["name"] == "suggest_tie_points")[
        "result"
    ]["points"]
    assert points
    assert all(
        p["seismic_ms"] == pytest.approx(p["time_ms"] + p["shift_ms"], abs=0.1) for p in points
    )

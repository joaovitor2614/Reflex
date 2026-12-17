from typing import Any

import pytest

from app.agent.config import Config, Event
from app.agent.graph import run_agent
from app.agent.session import TieSession
from app.well_tie import adjust, model
from app.well_tie.config import Limits, TieInputs, TieState
from tests.conftest import FakeChat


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
        [("apply_bulk_shift", {"shift_ms": best_shift(inputs)})],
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
        inputs, [("apply_bulk_shift", {"shift_ms": 24, "reason": "lag"}), ("finish", {})]
    )

    first = types(events).index("proposal")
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
    _, events = run(inputs, [("apply_bulk_shift", {"shift_ms": 5000}), ("finish", {})])

    assert "candidate" not in types(events)
    assert [e["stalled"] for e in events if e["type"] == "iteration"] == [1]

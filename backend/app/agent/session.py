"""State of one agentic tie. The model proposes; this class computes, judges and limits."""

from dataclasses import asdict, replace
from typing import Any

from langchain_core.messages import AnyMessage

from app.agent import tools
from app.agent.config import (
    ApplyBulkShift,
    ApplyTiePoint,
    Config,
    Emit,
    Event,
    Finish,
    RotatePhase,
    SetTieRange,
    SetTop,
    SuggestBulkShift,
    SuggestTiePoints,
    SuggestTieRange,
)
from app.agent.view import build_view
from app.core.exceptions import InvalidInputError
from app.well_tie import adjust, model, quality
from app.well_tie.config import TieInputs, TieState, Top

MIN_GAIN = 0.002


class TieSession:
    def __init__(self, inputs: TieInputs, emit: Emit, config: Config | None = None) -> None:
        self.inputs = inputs
        self.emit = emit
        self.config = config or Config()
        self.state = TieState()
        self.evaluation = model.evaluate(inputs, self.state)
        self.iteration = 0
        self.stalled = 0
        self.failures = 0
        self.turns = 0
        self.status: str | None = None
        self.summary = ""
        # The tie range is chosen once, before any other tool works.
        self.range_set = False
        # What the agent and its tools said, kept for the chat that explains the tie.
        self.messages: list[AnyMessage] = []

    def metrics(self) -> dict[str, float]:
        return {k: round(v, 3) for k, v in asdict(self.evaluation.metrics).items()}

    def target_met(self) -> bool:
        metrics = self.evaluation.metrics
        return (
            metrics.correlation >= self.config.target_correlation
            and abs(metrics.lag_ms) <= self.config.target_lag_ms
        )

    def goal(self) -> Event:
        """What the agent is working towards, for the browser to show progress against."""
        config = self.config
        return {
            "target_correlation": config.target_correlation,
            "target_lag_ms": config.target_lag_ms,
            "max_iterations": config.max_iterations,
            "max_stalled": config.max_stalled,
        }

    def stop(self, status: str, summary: str = "") -> None:
        self.status = self.status or status
        self.summary = self.summary or summary

    def fail(self, message: str) -> str:
        """A turn without a usable tool call."""
        self.failures += 1
        self.emit({"type": "warning", "message": message})
        if self.failures >= self.config.max_failures:
            self.stop("failed", "The model did not produce a valid tool call.")
        return message

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:  # Any: JSON
        try:
            args = tools.parse_call(name, arguments)
        except InvalidInputError as error:
            return {"error": self.fail(str(error))}
        if not self.range_set and not isinstance(args, (SuggestTieRange, SetTieRange, Finish)):
            return {
                "error": self.fail("Choose the tie range first: suggest_tie_range, set_tie_range.")
            }
        self.failures = 0
        # Said before it is done, so the browser can show what the agent chose.
        self.emit(
            {
                "type": "proposal",
                "name": name,
                "reason": args.reason,
                "args": args.model_dump(exclude={"reason"}),
            }
        )

        if isinstance(args, Finish):
            self.stop("finished", args.summary)
            return {"status": "finished"}
        if isinstance(args, SuggestTieRange):
            return self._suggest_range(name, args.reason)
        if isinstance(args, SetTieRange):
            return self._set_range(args)
        if isinstance(args, SuggestBulkShift):
            shift, corr = adjust.suggest_bulk_shift(
                self.inputs, self.evaluation, self.state, self.config.limits
            )
            result: Event = {"shift_ms": shift, "correlation_if_applied": round(corr, 3)}
            return self._report(name, args.reason, result)
        if isinstance(args, SuggestTiePoints):
            points = adjust.suggest_tie_points(self.inputs, self.evaluation, args.max_points)
            result = {
                "points": [
                    {"time_ms": t, "shift_ms": s, "seismic_ms": round(t + s, 1)} for t, s in points
                ]
            }
            return self._report(name, args.reason, result)

        if isinstance(args, ApplyBulkShift):
            candidate = adjust.shift_bulk(self.state, args.shift_ms)
            label = f"Time shift {args.shift_ms:+.0f} ms"
        elif isinstance(args, SetTop):
            start, end = model.window_limits(self.inputs)
            if not (start <= args.well_ms <= end and start <= args.seismic_ms <= end):
                return {"error": f"Both times must be between {start:.0f} and {end:.0f} ms."}
            candidate = adjust.add_top(
                self.inputs, self.state, args.well_ms, args.seismic_ms, self.iteration + 1
            )
            label = f"Top {args.well_ms:.0f} → {args.seismic_ms:.0f} ms"
            return self._judge(candidate, label, args.reason, top=candidate.tops[-1])
        elif isinstance(args, ApplyTiePoint):
            start, end = model.window_limits(self.inputs)
            if not start <= args.time_ms <= end:
                return {"error": f"time_ms must be between {start:.0f} and {end:.0f}."}
            candidate = adjust.add_tie_point(self.inputs, self.state, args.time_ms, args.shift_ms)
            label = f"Stretch and squeeze {args.shift_ms:+.0f} ms at {args.time_ms:.0f} ms"
        else:
            assert isinstance(args, RotatePhase)
            candidate = adjust.rotate(self.state, args.degrees)
            label = f"Phase rotation {args.degrees:+.0f} degrees"
        return self._judge(candidate, label, args.reason)

    def _suggest_range(self, name: str, reason: str) -> Event:
        found = quality.candidate_ranges(self.inputs, self.config.quality)
        if not found:
            start, end = model.window_limits(self.inputs)
            self.range_set = True
            message = (
                "No stretch passes the criteria, so the default window "
                f"{start:.0f} to {end:.0f} ms is used."
            )
            self.emit({"type": "warning", "message": message})
            self._emit_range(start, end, message)
            return {"ranges": [], "note": message}
        ranges = [
            {
                "top_ms": c.top_ms,
                "bottom_ms": c.bottom_ms,
                "length_ms": c.length_ms,
                "bad_fraction": round(c.bad_fraction, 3),
            }
            for c in found
        ]
        return self._report(name, reason, {"ranges": ranges})

    def _set_range(self, args: SetTieRange) -> Event:
        if self.range_set:
            return {"error": "The tie range is already set."}
        try:
            top, bottom = quality.validate_range(
                self.inputs, args.top_ms, args.bottom_ms, self.config.quality
            )
        except InvalidInputError as error:
            return {"error": str(error)}
        self.range_set = True
        self.inputs = replace(self.inputs, window_ms=(top, bottom))
        self.evaluation = model.evaluate(self.inputs, self.state)
        self._emit_range(top, bottom, args.reason)
        if self.target_met():
            self.stop("target_met", "The tie already meets the target in this range.")
        return {"top_ms": top, "bottom_ms": bottom, "metrics": self.metrics()}

    def _emit_range(self, top: float, bottom: float, reason: str) -> None:
        self.emit(
            {
                "type": "range",
                "top_ms": top,
                "bottom_ms": bottom,
                "reason": reason,
                "metrics": self.metrics(),
                "view": build_view(self.inputs, self.evaluation, self.state),
            }
        )

    def _report(self, name: str, reason: str, result: Event) -> Event:
        self.emit({"type": "tool", "name": name, "reason": reason, "result": result})
        return result

    def _judge(self, candidate: TieState, label: str, reason: str, top: Top | None = None) -> Event:
        self.iteration += 1
        before = self.metrics()
        message = adjust.violation(self.inputs, candidate, self.config.limits)
        view = None
        if message:
            status = "blocked"
        else:
            result = model.evaluate(self.inputs, candidate)
            # The change as it would be, before it is kept or undone.
            self.emit(
                {
                    "type": "candidate",
                    "label": label,
                    "view": build_view(self.inputs, result, candidate),
                }
            )
            gain = result.metrics.correlation - self.evaluation.metrics.correlation
            closer = abs(result.metrics.lag_ms) < abs(self.evaluation.metrics.lag_ms)
            if gain > MIN_GAIN or (gain >= -MIN_GAIN and closer):
                status = "kept"
                message = f"Correlation changed by {gain:+.3f}."
                self.state, self.evaluation = candidate, result
                view = build_view(self.inputs, result, candidate)
            else:
                status = "reverted"
                message = f"No improvement (correlation {gain:+.3f}), so it was undone."
        self.stalled = 0 if status == "kept" else self.stalled + 1
        outcome: Event = {
            "status": status,
            "message": message,
            "metrics_before": before,
            "metrics_after": self.metrics(),
        }
        self.emit(
            {
                "type": "iteration",
                "number": self.iteration,
                "action": label,
                "reason": reason,
                "view": view,
                "top": None if top is None else asdict(top),
                "stalled": self.stalled,
                **outcome,
            }
        )
        if self.target_met():
            self.stop("target_met", "The tie reached the quality target.")
        elif self.stalled >= self.config.max_stalled:
            self.stop("no_improvement", "Stopped after several changes without improvement.")
        elif self.iteration >= self.config.max_iterations:
            self.stop("max_iterations", "Stopped at the iteration limit.")
        return outcome

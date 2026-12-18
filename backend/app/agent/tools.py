"""Tools offered to the model and parsing of its calls."""

from typing import Any

from pydantic import ValidationError

from app.agent.config import (
    ApplyBulkShift,
    ApplyTiePoint,
    Finish,
    RotatePhase,
    SetTieRange,
    SetTop,
    SuggestBulkShift,
    SuggestTiePoints,
    SuggestTieRange,
    ToolArgs,
)
from app.core.exceptions import InvalidInputError

TOOLS: dict[str, tuple[type[ToolArgs], str]] = {
    "suggest_tie_range": (
        SuggestTieRange,
        "List the stretches where the logs are good and the seismic has signal. Changes nothing.",
    ),
    "set_tie_range": (SetTieRange, "Choose where the tie is measured. Allowed once, first."),
    "suggest_bulk_shift": (SuggestBulkShift, "Find the best constant time shift. Changes nothing."),
    "apply_bulk_shift": (ApplyBulkShift, "Shift the whole time-depth relationship."),
    "suggest_tie_points": (
        SuggestTiePoints,
        "Propose local stretch and squeeze points from the data. Changes nothing.",
    ),
    "apply_tie_point": (ApplyTiePoint, "Stretch or squeeze around one time."),
    "set_top": (
        SetTop,
        "Tie one event: the synthetic event at well_ms belongs at seismic_ms on the seismic.",
    ),
    "rotate_phase": (RotatePhase, "Rotate the phase of the chosen wavelet."),
    "finish": (Finish, "Stop when no further change is worthwhile."),
}


def tool_schemas() -> list[dict[str, Any]]:  # Any: JSON schema
    return [
        {
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": schema.model_json_schema(),
            },
        }
        for name, (schema, description) in TOOLS.items()
    ]


def parse_call(name: str, arguments: dict[str, Any]) -> ToolArgs:  # Any: model output
    if name not in TOOLS:
        raise InvalidInputError(f"Unknown tool {name!r}. Use one of: {', '.join(TOOLS)}.")
    try:
        return TOOLS[name][0].model_validate(arguments)
    except ValidationError as error:
        problems = "; ".join(f"{e['loc']}: {e['msg']}" for e in error.errors())
        raise InvalidInputError(f"Invalid arguments for {name}: {problems}") from None

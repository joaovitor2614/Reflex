"""Tool schemas offered to the model. Arguments are few and flat on purpose."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.exceptions import InvalidInputError


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    reason: str = Field(description="One short sentence saying why you chose this action.")


class SuggestBulkShift(_Args):
    pass


class ApplyBulkShift(_Args):
    shift_ms: float = Field(description="Milliseconds. Positive moves the synthetic later.")


class SuggestTiePoints(_Args):
    max_points: int = Field(ge=1, le=8)


class ApplyTiePoint(_Args):
    time_ms: float = Field(description="Two-way time of the event to move.")
    shift_ms: float = Field(description="Milliseconds. Positive moves it later.")


class RotatePhase(_Args):
    degrees: float = Field(ge=-180, le=180)


class Finish(_Args):
    summary: str = Field(description="Result of the tie, in two or three sentences.")


TOOLS: dict[str, tuple[type[_Args], str]] = {
    "suggest_bulk_shift": (SuggestBulkShift, "Find the best constant time shift. Changes nothing."),
    "apply_bulk_shift": (ApplyBulkShift, "Shift the whole time-depth relationship."),
    "suggest_tie_points": (
        SuggestTiePoints,
        "Propose local stretch and squeeze points from the data. Changes nothing.",
    ),
    "apply_tie_point": (ApplyTiePoint, "Stretch or squeeze around one time."),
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


def parse_call(name: str, arguments: dict[str, Any]) -> _Args:  # Any: model output
    if name not in TOOLS:
        raise InvalidInputError(f"Unknown tool {name!r}. Use one of: {', '.join(TOOLS)}.")
    try:
        return TOOLS[name][0].model_validate(arguments)
    except ValidationError as error:
        problems = "; ".join(f"{e['loc']}: {e['msg']}" for e in error.errors())
        raise InvalidInputError(f"Invalid arguments for {name}: {problems}") from None

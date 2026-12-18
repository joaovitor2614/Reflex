"""Types of the agent harness."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Annotated, Any, Protocol, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, ConfigDict, Field

from app.well_tie.config import Limits, QualityConfig

Event = dict[str, Any]  # Any: JSON payload
Emit = Callable[[Event], None]


@dataclass(frozen=True)
class Config:
    limits: Limits = Limits()
    quality: QualityConfig = QualityConfig()
    target_correlation: float = 0.80
    target_lag_ms: float = 4.0
    max_iterations: int = 45
    max_stalled: int = 10
    max_failures: int = 3
    max_turns: int = 40


class Chat(Protocol):
    def bind_tools(self, tools: Sequence[Any]) -> Any: ...  # Any: LangChain runnable

    def invoke(self, messages: Sequence[Any], /) -> Any: ...  # Any: LangChain message


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]


# Tool arguments are few and flat on purpose.
class ToolArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    reason: str = Field(description="One short sentence saying why you chose this action.")


class SuggestTieRange(ToolArgs):
    pass


class SetTieRange(ToolArgs):
    top_ms: float = Field(description="Two-way time where the tie range starts.")
    bottom_ms: float = Field(description="Two-way time where the tie range ends.")


class SetTop(ToolArgs):
    well_ms: float = Field(description="Time of the event on the synthetic.")
    seismic_ms: float = Field(description="Time of the same event on the seismic.")


class SuggestBulkShift(ToolArgs):
    pass


class ApplyBulkShift(ToolArgs):
    shift_ms: float = Field(description="Milliseconds. Positive moves the synthetic later.")


class SuggestTiePoints(ToolArgs):
    max_points: int = Field(ge=1, le=8)


class ApplyTiePoint(ToolArgs):
    time_ms: float = Field(description="Two-way time of the event to move.")
    shift_ms: float = Field(description="Milliseconds. Positive moves it later.")


class RotatePhase(ToolArgs):
    degrees: float = Field(ge=-180, le=180)


class Finish(ToolArgs):
    summary: str = Field(description="Result of the tie, in two or three sentences.")

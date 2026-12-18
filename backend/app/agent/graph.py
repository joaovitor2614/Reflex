"""LangGraph loop: ask the model for one action, execute it, repeat until a stop rule."""

import json
from collections.abc import Callable

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph

from app.agent.config import AgentState, Chat
from app.agent.session import TieSession
from app.agent.tools import tool_schemas
from app.agent.view import build_view
from app.well_tie import model

SYSTEM_PROMPT = """You are a geophysicist tying a well to seismic data.
You improve the match between a synthetic trace and the seismic trace by calling tools.
Call exactly one tool per turn and always give a short reason.

Recommended order:
0. suggest_tie_range, then set_tie_range with one of the listed stretches. Nothing else works
   before this. A good range has good DT and RHOB (no washouts, spikes or filled sections), enough
   seismic signal, stays away from the ends of the synthetic, and is several wavelengths long.
1. suggest_bulk_shift, then apply_bulk_shift with the suggested value.
2. suggest_tie_points, then set_top for the points, one at a time: the event at well_ms on the
   synthetic belongs at seismic_ms on the seismic.
3. rotate_phase only if the residual phase is larger than 15 degrees.
4. finish when nothing else is worth trying.

Positive lag_ms means the synthetic should move later.
A change that does not improve the tie is undone automatically, so do not repeat it.
Limits on velocity change are enforced; a blocked change must be made smaller."""


def _opening(session: TieSession) -> str:
    start, end = model.window_limits(session.inputs)
    config = session.config
    return (
        f"Default window: {start:.0f} to {end:.0f} ms. Choose the tie range first.\n"
        f"Target: correlation >= {config.target_correlation} and "
        f"|lag_ms| <= {config.target_lag_ms}.\n"
        f"Current metrics: {json.dumps(session.metrics())}"
    )


def run_agent(session: TieSession, chat: Chat, should_stop: Callable[[], bool]) -> None:
    llm = chat.bind_tools(tool_schemas())

    def ask(state: AgentState) -> AgentState:
        session.turns += 1
        session.emit({"type": "thinking", "turn": session.turns})
        return {"messages": [llm.invoke(state["messages"])]}

    def act(state: AgentState) -> AgentState:
        reply = state["messages"][-1]
        assert isinstance(reply, AIMessage)
        if should_stop():
            session.stop("stopped", "Stopped by the user.")
            return {"messages": []}
        if not reply.tool_calls:
            message = session.fail("No tool was called. Call exactly one tool.")
            return {"messages": [HumanMessage(message)]}
        first, *others = reply.tool_calls
        result = session.execute(first["name"], first["args"])
        answers: list[AnyMessage] = [
            ToolMessage(json.dumps(result), tool_call_id=first["id"] or "")
        ]
        answers += [
            ToolMessage("Ignored: call one tool per turn.", tool_call_id=call["id"] or "")
            for call in others
        ]
        if session.turns >= session.config.max_turns:
            session.stop("max_iterations", "Stopped at the turn limit.")
        return {"messages": answers}

    graph = StateGraph(AgentState)
    graph.add_node("model", ask)
    graph.add_node("act", act)
    graph.add_edge(START, "model")
    graph.add_edge("model", "act")
    graph.add_conditional_edges("act", lambda _: END if session.status else "model")

    session.emit(
        {
            "type": "started",
            "view": build_view(session.inputs, session.evaluation, session.state),
            "goal": session.goal(),
        }
    )
    final = graph.compile().invoke(
        {"messages": [SystemMessage(SYSTEM_PROMPT), HumanMessage(_opening(session))]},
        {"recursion_limit": session.config.max_turns * 2 + 5},
    )
    session.messages = final["messages"]
    session.emit(
        {
            "type": "finished",
            "status": session.status,
            "summary": session.summary,
            "metrics": session.metrics(),
            "view": build_view(session.inputs, session.evaluation, session.state),
        }
    )

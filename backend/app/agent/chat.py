"""Answers questions about a finished tie. Read only: no tools, no changes to the tie."""

import json
from collections.abc import Sequence

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, SystemMessage, ToolMessage

from app.agent.config import Chat
from app.agent.session import TieSession

MAX_TRANSCRIPT_CHARS = 12_000

CHAT_PROMPT = """You explain a finished well-to-seismic tie to a geophysicist.
Use only the record below. Every number you quote must appear in it; never compute or invent one.
If the record does not answer the question, say so.
You can only explain. You cannot change the tie, run tools or start a new run.
Answer briefly, in plain language, in the language of the question."""


def transcript(messages: Sequence[AnyMessage]) -> str:
    """The agent's work as plain lines: what it chose, what the code answered."""
    lines: list[str] = []
    for message in messages:
        if isinstance(message, AIMessage):
            for call in message.tool_calls:
                lines.append(f"Agent chose {call['name']} {json.dumps(call['args'])}")
        elif isinstance(message, ToolMessage):
            lines.append(f"Code answered {message.content}")
        elif isinstance(message, HumanMessage):
            lines.append(f"Note: {message.content}")
    text = "\n".join(lines)
    return text[-MAX_TRANSCRIPT_CHARS:]


def record(session: TieSession) -> str:
    return (
        f"Outcome: {session.status}. {session.summary}\n"
        f"Final metrics: {json.dumps(session.metrics())}\n"
        f"Goal: correlation >= {session.config.target_correlation}, "
        f"|lag_ms| <= {session.config.target_lag_ms}.\n"
        f"Steps:\n{transcript(session.messages)}"
    )


def explain(
    session: TieSession, history: Sequence[tuple[str, str]], question: str, chat: Chat
) -> str:
    messages: list[AnyMessage] = [SystemMessage(f"{CHAT_PROMPT}\n\nRECORD\n{record(session)}")]
    for role, content in history:
        messages.append(HumanMessage(content) if role == "user" else AIMessage(content))
    messages.append(HumanMessage(question))
    return str(chat.invoke(messages).content).strip()

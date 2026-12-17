"""Runs the agent in a background thread, one tie at a time."""

import threading
import uuid
from collections.abc import Callable

from loguru import logger

from app.agent.chat import explain
from app.agent.config import Chat, Config, Event
from app.agent.graph import run_agent
from app.agent.session import TieSession
from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.datasets import DatasetRepository
from app.schemas.runs import ChatReply, ChatRequest, RunRequest
from app.services.config import Run

MAX_KEPT_RUNS = 20


class RunService:
    def __init__(self) -> None:
        self.runs: dict[str, Run] = {}
        self._lock = threading.Lock()

    def start(
        self,
        request: RunRequest,
        repository: DatasetRepository,
        chat_factory: Callable[[], Chat],
        config: Config | None = None,
    ) -> Run:
        with self._lock:
            if any(not run.done for run in self.runs.values()):
                raise ConflictError("A tie is already running. Stop it or wait for it to finish.")
            inputs = repository.tie_inputs(
                request.well_id,
                request.dt_curve,
                request.rhob_curve,
                request.checkshot_id,
                request.wavelet_id,
                request.seismic_id,
            )
            chat = chat_factory()
            events: list[Event] = []
            session = TieSession(inputs, events.append, config)
            run = Run(
                id=uuid.uuid4().hex,
                well_id=request.well_id,
                position=repository.position(request.well_id),
                session=session,
                events=events,
            )
            while len(self.runs) >= MAX_KEPT_RUNS:
                del self.runs[next(iter(self.runs))]
            self.runs[run.id] = run
        threading.Thread(target=self._work, args=(run, chat), daemon=True).start()
        return run

    def _work(self, run: Run, chat: Chat) -> None:
        try:
            run_agent(run.session, chat, run.cancel.is_set)
        except Exception as error:  # the thread boundary: report, never swallow
            logger.exception("Tie run {} failed", run.id)
            run.events.append(
                {
                    "type": "error",
                    "message": f"The run failed ({type(error).__name__}). "
                    "Check that LM Studio is running with a model that supports tools.",
                }
            )
        finally:
            run.done = True

    def ask(self, run_id: str, request: ChatRequest, chat_factory: Callable[[], Chat]) -> ChatReply:
        run = self.get(run_id)
        if not run.done or run.session.status is None:
            raise ConflictError("The chat opens when the tie has finished.")
        chat = chat_factory()
        history = [(m.role, m.content) for m in request.history]
        try:
            reply = explain(run.session, history, request.question, chat)
        except Exception as error:  # the model is another process: say what to check
            logger.exception("Chat about run {} failed", run_id)
            raise ConflictError(
                f"The model did not answer ({type(error).__name__}). Check LM Studio."
            ) from error
        return ChatReply(reply=reply or "The model gave no answer. Try asking again.")

    def get(self, run_id: str) -> Run:
        if run_id not in self.runs:
            raise NotFoundError("This run does not exist.")
        return self.runs[run_id]

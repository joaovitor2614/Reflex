"""Runs the agent in a background thread, one tie at a time."""

import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from loguru import logger

from app.agent.graph import Chat, run_agent
from app.agent.session import Config, Event, TieSession
from app.core.exceptions import ConflictError, NotFoundError
from app.repositories.datasets import DatasetRepository
from app.schemas.runs import RunRequest

MAX_KEPT_RUNS = 20


@dataclass
class Run:
    id: str
    well_id: str
    position: tuple[int, int]
    session: TieSession
    events: list[Event] = field(default_factory=list)
    cancel: threading.Event = field(default_factory=threading.Event)
    done: bool = False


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
            )
            chat = chat_factory()
            events: list[Event] = []
            session = TieSession(inputs, events.append, config)
            run = Run(
                id=uuid.uuid4().hex,
                well_id=request.well_id,
                position=repository.position(repository.logs(request.well_id)),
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

    def get(self, run_id: str) -> Run:
        if run_id not in self.runs:
            raise NotFoundError("This run does not exist.")
        return self.runs[run_id]

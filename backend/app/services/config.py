"""Types of the service layer."""

import threading
from dataclasses import dataclass, field

from app.agent.config import Event
from app.agent.session import TieSession


@dataclass
class Run:
    id: str
    well_id: str
    position: tuple[float, float]
    session: TieSession
    events: list[Event] = field(default_factory=list)
    cancel: threading.Event = field(default_factory=threading.Event)
    done: bool = False

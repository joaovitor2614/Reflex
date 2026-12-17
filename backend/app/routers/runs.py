import asyncio
import json
from collections.abc import AsyncIterator, Callable

from fastapi import APIRouter, Depends, Header, Response
from fastapi.responses import StreamingResponse

from app.agent.config import Chat
from app.repositories.datasets import DatasetRepository
from app.routers.deps import get_chat_factory, get_repository, get_runs
from app.schemas.runs import ChatReply, ChatRequest, RunCreated, RunRequest
from app.services.config import Run
from app.services.exports import export_file
from app.services.runs import RunService

router = APIRouter(prefix="/runs", tags=["runs"])

POLL_SECONDS = 0.1


@router.post("", status_code=201)
def create_run(
    request: RunRequest,
    repository: DatasetRepository = Depends(get_repository),
    runs: RunService = Depends(get_runs),
    chat_factory: Callable[[], Chat] = Depends(get_chat_factory),
) -> RunCreated:
    return RunCreated(id=runs.start(request, repository, chat_factory).id)


async def _stream(run: Run, start: int) -> AsyncIterator[str]:
    index = start
    idle = 0.0
    while True:
        finished = run.done
        while index < len(run.events):
            yield f"id: {index}\ndata: {json.dumps(run.events[index])}\n\n"
            index += 1
            idle = 0.0
        if finished:
            yield "event: end\ndata: {}\n\n"
            return
        await asyncio.sleep(POLL_SECONDS)
        idle += POLL_SECONDS
        if idle >= 15:
            yield ": keep-alive\n\n"
            idle = 0.0


@router.get("/{run_id}/events")
async def events(
    run_id: str,
    runs: RunService = Depends(get_runs),
    last_event_id: int | None = Header(default=None),
) -> StreamingResponse:
    start = 0 if last_event_id is None else max(last_event_id + 1, 0)
    return StreamingResponse(
        _stream(runs.get(run_id), start),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{run_id}/stop", status_code=202)
def stop_run(run_id: str, runs: RunService = Depends(get_runs)) -> RunCreated:
    runs.get(run_id).cancel.set()
    return RunCreated(id=run_id)


@router.post("/{run_id}/chat")
def chat(
    run_id: str,
    request: ChatRequest,
    runs: RunService = Depends(get_runs),
    chat_factory: Callable[[], Chat] = Depends(get_chat_factory),
) -> ChatReply:
    return runs.ask(run_id, request, chat_factory)


@router.get("/{run_id}/exports/{name}")
def export(run_id: str, name: str, runs: RunService = Depends(get_runs)) -> Response:
    run = runs.get(run_id)
    if not run.done:
        return Response("The tie is still running.", status_code=409)
    session = run.session
    content = export_file(name, run.well_id, run.position, session.inputs, session.evaluation)
    return Response(
        content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{run.well_id}_{name}"'},
    )

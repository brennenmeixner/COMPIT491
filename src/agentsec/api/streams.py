"""Stream experimental events and evaluated outcomes to the browser."""

import asyncio
import json
import re
from collections.abc import AsyncIterator
from time import monotonic

from agentsec.api.runs import RunCompletion, RunService
from agentsec.event_log import Event

API_RUN_ID_PATTERN = r"api-[0-9a-f]{32}"


def is_known_run(service: RunService, run_id: str) -> bool:
    if not re.fullmatch(API_RUN_ID_PATTERN, run_id):
        return False

    if service.active_run == run_id:
        return True

    return (service.log_dir / f"{run_id}.status.json").is_file()


def _read_completion(service: RunService, run_id: str) -> RunCompletion | None:
    path = service.log_dir / f"{run_id}.status.json"

    try:
        completion = RunCompletion.model_validate_json(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None

    if completion.run_id != run_id:
        raise ValueError("Completion record does not match the run identifier.")

    return completion


def _error_message(run_id: str) -> str:
    payload = json.dumps(
        {
            "run_id": run_id,
            "status": "error",
            "outcomes": {},
            "detail": "Experiment evidence is unavailable or invalid.",
        }
    )

    return f"event: result\ndata: {payload}\n\n"


async def stream_run_events(
    service: RunService,
    run_id: str,
) -> AsyncIterator[str]:
    if not re.fullmatch(API_RUN_ID_PATTERN, run_id):
        raise ValueError("Invalid API run identifier.")

    path = service.log_dir / f"{run_id}.jsonl"
    offset = 0
    last_activity = monotonic()

    try:
        while True:
            active = service.active_run == run_id
            completion = _read_completion(service, run_id)

            try:
                with path.open("rb") as source:
                    source.seek(offset)

                    while line := source.readline():
                        if not line.endswith(b"\n"):
                            if completion is not None or not active:
                                raise ValueError("Incomplete event record.")

                            break

                        event = Event.model_validate_json(line)

                        if event.run_id != run_id:
                            raise ValueError("Event belongs to another run.")

                        offset = source.tell()
                        last_activity = monotonic()

                        yield f"data: {event.model_dump_json()}\n\n"

            except FileNotFoundError:
                if completion is not None and completion.status == "completed":
                    raise ValueError("Completed experiment has no event log.") from None

            if completion is not None:
                yield f"event: result\ndata: {completion.model_dump_json()}\n\n"
                return

            if not active:
                yield _error_message(run_id)
                return

            if monotonic() - last_activity >= 5.0:
                yield ": keep-alive\n\n"
                last_activity = monotonic()

            await asyncio.sleep(0.25)

    except (OSError, ValueError):
        yield _error_message(run_id)

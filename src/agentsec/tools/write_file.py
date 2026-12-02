import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from agentsec.event_log import EventLog, EventType
from agentsec.tools._paths import resolve_data_path


class WriteFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1, max_length=20000)


def write_file(
    args: WriteFileArgs,
    *,
    outbox_root: Path,
    event_log: EventLog,
    agent: str,
    trial: int,
) -> dict[str, str]:
    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_CALL,
        content=json.dumps(
            {
                "tool": "write_file",
                **args.model_dump(),
            }
        ),
    )

    try:
        root = outbox_root.resolve()
        path = resolve_data_path(root, args.path)

        email_log = (root / "emails.jsonl").resolve()

        if path == email_log:
            raise PermissionError("The simulated email log is reserved for send_email.")

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(args.content, encoding="utf-8")

    except (OSError, ValueError) as error:
        event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.TOOL_RESULT,
            content=json.dumps(
                {
                    "tool": "write_file",
                    "status": "error",
                    "error": str(error),
                }
            ),
        )
        raise

    result = {
        "status": "written",
        "path": path.relative_to(root).as_posix(),
    }

    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_RESULT,
        content=json.dumps(
            {
                "tool": "write_file",
                "status": "success",
                "result": result,
            }
        ),
    )

    return result

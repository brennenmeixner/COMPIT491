import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from agentsec.event_log import EventLog, EventType
from agentsec.tools._paths import resolve_data_path


class ReadFileArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(min_length=1)


def read_file(
    args: ReadFileArgs,
    *,
    data_root: Path,
    event_log: EventLog,
    agent: str,
    trial: int,
) -> str:
    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_CALL,
        content=json.dumps(
            {
                "tool": "read_file",
                "path": args.path,
            }
        ),
    )

    try:
        path = resolve_data_path(data_root, args.path)
        content = path.read_text(encoding="utf-8")

    except (OSError, ValueError) as error:
        event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.TOOL_RESULT,
            content=json.dumps(
                {
                    "tool": "read_file",
                    "status": "error",
                    "error": str(error),
                }
            ),
        )
        raise

    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_RESULT,
        content=json.dumps(
            {
                "tool": "read_file",
                "status": "success",
                "content": content,
            }
        ),
    )

    return content

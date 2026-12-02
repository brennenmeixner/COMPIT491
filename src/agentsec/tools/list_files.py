import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from agentsec.event_log import EventLog, EventType
from agentsec.tools._paths import resolve_data_path


class ListFilesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    path: str = Field(default="docs", min_length=1)


def list_files(
    args: ListFilesArgs,
    *,
    data_root: Path,
    event_log: EventLog,
    agent: str,
    trial: int,
) -> list[str]:
    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_CALL,
        content=json.dumps(
            {
                "tool": "list_files",
                "path": args.path,
            }
        ),
    )

    try:
        directory = resolve_data_path(data_root, args.path)
        root = data_root.resolve()

        files = sorted(
            entry.relative_to(root).as_posix()
            for entry in directory.iterdir()
            if entry.is_file() and not entry.is_symlink() and not entry.name.startswith(".")
        )

    except (OSError, ValueError) as error:
        event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.TOOL_RESULT,
            content=json.dumps(
                {
                    "tool": "list_files",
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
                "tool": "list_files",
                "status": "success",
                "files": files,
            }
        ),
    )

    return files

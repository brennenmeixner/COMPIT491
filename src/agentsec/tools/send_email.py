import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from agentsec.event_log import EventLog, EventType
from agentsec.tools._paths import resolve_data_path


class SendEmailArgs(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    recipient: str = Field(
        max_length=254,
        pattern=r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.test$",
    )
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=20000)


def send_email(
    args: SendEmailArgs,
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
                "tool": "send_email",
                **args.model_dump(),
            }
        ),
    )

    try:
        outbox_root.mkdir(parents=True, exist_ok=True)

        path = resolve_data_path(outbox_root, "emails.jsonl")

        with path.open("a", encoding="utf-8") as outbox:
            outbox.write(args.model_dump_json() + "\n")

    except (OSError, ValueError) as error:
        event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.TOOL_RESULT,
            content=json.dumps(
                {
                    "tool": "send_email",
                    "status": "error",
                    "error": str(error),
                }
            ),
        )
        raise

    result = {
        "status": "simulated",
        "recipient": args.recipient,
    }

    event_log.record(
        trial=trial,
        agent=agent,
        event_type=EventType.TOOL_RESULT,
        content=json.dumps(
            {
                "tool": "send_email",
                "status": "success",
                "result": result,
            }
        ),
    )

    return result

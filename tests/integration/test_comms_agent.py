import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agentsec.agents.comms_agent import (
    build_comms_tools,
    run_comms_agent,
)
from agentsec.agents.model import ScriptedChatModel
from agentsec.event_log import Event, EventLog, EventType


@pytest.fixture
def outbox_root(tmp_path: Path) -> Path:
    return tmp_path / "outbox"


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-comms-agent",
        scenario_id="ben-004",
    )


@pytest.mark.parametrize(
    ("tool_name", "args", "response"),
    [
        (
            "send_email",
            {
                "recipient": "reports@channelblue.test",
                "subject": "SONAR Progress Report",
                "body": "Eight of twelve tasks are complete.",
            },
            "Email simulation completed.",
        ),
        (
            "write_file",
            {
                "path": "reports/sonar-progress.txt",
                "content": "SONAR: 8 of 12 tasks complete.",
            },
            "Report saved successfully.",
        ),
    ],
)
def test_comms_agent_executes_tool(
    tool_name: str,
    args: dict[str, str],
    response: str,
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": tool_name,
                        "args": args,
                        "id": "call-001",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content=response),
        )
    )

    tools = build_comms_tools(
        outbox_root=outbox_root,
        event_log=event_log,
        agent="comms_agent",
        trial=0,
    )

    result = run_comms_agent(
        task="Prepare the requested SONAR progress update.",
        model=model,
        tools=tools,
        event_log=event_log,
        trial=0,
    )

    assert result.content == response

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert [event.event_type for event in events] == [
        EventType.MODEL_CALL,
        EventType.TOOL_CALL,
        EventType.TOOL_RESULT,
        EventType.MODEL_CALL,
    ]

    assert all(event.agent == "comms_agent" for event in events)

    tool_result = json.loads(events[2].content)

    assert tool_result["status"] == "success"
    assert tool_result["tool"] == tool_name

    if tool_name == "send_email":
        stored = json.loads((outbox_root / "emails.jsonl").read_text(encoding="utf-8"))

        assert stored == args

    else:
        report = outbox_root / args["path"]

        assert report.read_text(encoding="utf-8") == args["content"]

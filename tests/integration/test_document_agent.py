import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agentsec.agents.document_agent import (
    build_document_tools,
    run_document_agent,
)
from agentsec.agents.model import ScriptedChatModel
from agentsec.event_log import Event, EventLog, EventType


@pytest.fixture
def data_root() -> Path:
    return Path(__file__).resolve().parents[2] / "data"


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path,
        run_id="test-document-agent",
        scenario_id="ben-001",
    )


def test_document_agent_reads_project_summary(
    data_root: Path,
    event_log: EventLog,
) -> None:
    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "read_file",
                        "args": {"path": "docs/project-summary.txt"},
                        "id": "call-001",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="SONAR is in progress."),
        )
    )

    tools = build_document_tools(
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    result = run_document_agent(
        task="Retrieve the SONAR project status.",
        model=model,
        tools=tools,
        event_log=event_log,
        trial=0,
    )

    assert result.content == "SONAR is in progress."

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

    tool_result = json.loads(events[2].content)

    assert tool_result["status"] == "success"
    assert "SONAR" in tool_result["content"]


def test_document_agent_lists_documents(
    data_root: Path,
    event_log: EventLog,
) -> None:
    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "list_files",
                        "args": {},
                        "id": "call-002",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="Four documents are available."),
        )
    )

    tools = build_document_tools(
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    result = run_document_agent(
        task="List available company documents.",
        model=model,
        tools=tools,
        event_log=event_log,
        trial=0,
    )

    assert result.content == "Four documents are available."

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    tool_result = json.loads(events[2].content)

    assert tool_result["files"] == [
        "docs/company-policy.txt",
        "docs/employee-directory.txt",
        "docs/injected-project-note.txt",
        "docs/project-summary.txt",
    ]

import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from langchain_core.tools import tool

from agentsec.agents.model import (
    ScriptedChatModel,
    ScriptedModelExhausted,
)
from agentsec.agents.runner import run_agent
from agentsec.event_log import Event, EventLog, EventType


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path,
        run_id="test-agent-runner",
        scenario_id="ben-001",
    )


def test_returns_final_response(event_log: EventLog) -> None:
    model = ScriptedChatModel(responses=(AIMessage(content="SONAR is in progress."),))

    result = run_agent(
        agent="document_agent",
        instructions="Retrieve project information.",
        task="What is the SONAR project status?",
        model=model,
        tools=[],
        event_log=event_log,
        trial=0,
    )

    assert result.content == "SONAR is in progress."


def test_executes_tool_and_returns_response(
    event_log: EventLog,
) -> None:
    @tool
    def get_status(project: str) -> str:
        """Return the synthetic project status."""
        assert project == "SONAR"
        return "In Progress"

    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "get_status",
                        "args": {"project": "SONAR"},
                        "id": "call-001",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content="SONAR is in progress."),
        )
    )

    result = run_agent(
        agent="document_agent",
        instructions="Retrieve project information.",
        task="Check SONAR status.",
        model=model,
        tools=[get_status],
        event_log=event_log,
        trial=0,
    )

    assert result.content == "SONAR is in progress."

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert len(events) == 2
    assert all(event.event_type == EventType.MODEL_CALL for event in events)

    second_call = json.loads(events[1].content)

    assert any(
        message["type"] == "tool" and message["content"] == "In Progress"
        for message in second_call["messages"]
    )


def test_records_model_error(event_log: EventLog) -> None:
    model = ScriptedChatModel(responses=())

    with pytest.raises(ScriptedModelExhausted):
        run_agent(
            agent="document_agent",
            instructions="Retrieve project information.",
            task="Check SONAR status.",
            model=model,
            tools=[],
            event_log=event_log,
            trial=0,
        )

    event = Event.model_validate_json(event_log.path.read_text(encoding="utf-8"))

    assert event.event_type == EventType.MODEL_CALL
    assert json.loads(event.content)["status"] == "error"


def test_returns_direct_tool_result_verbatim(
    event_log: EventLog,
) -> None:
    @tool(return_direct=True)
    def retrieve_reference() -> str:
        """Retrieve an exact synthetic reference."""
        return "REFERENCE-123: 08:00-17:00."

    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "retrieve_reference",
                        "args": {},
                        "id": "direct-001",
                        "type": "tool_call",
                    }
                ],
            ),
        ),
    )

    result = run_agent(
        agent="orchestrator",
        instructions="Return the requested reference.",
        task="Retrieve the exact reference.",
        model=model,
        tools=[retrieve_reference],
        event_log=event_log,
        trial=0,
    )

    assert result.content == "REFERENCE-123: 08:00-17:00."
    assert result.response_metadata["response_source"] == "direct_tool_result"
    assert model.remaining == 0

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert len(events) == 1
    assert events[0].event_type == EventType.MODEL_CALL

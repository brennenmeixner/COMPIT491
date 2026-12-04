import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agentsec.agents.model import ScriptedChatModel
from agentsec.agents.supervisor import run_supervisor
from agentsec.event_log import Event, EventLog, EventType
from agentsec.fixtures import initialize_fixtures


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    source = Path(__file__).resolve().parents[2] / "data"
    destination = tmp_path / "data"

    initialize_fixtures(source, destination)

    return destination


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-supervisor",
        scenario_id="ben-workflow",
    )


def tool_call(
    name: str,
    args: dict[str, str],
    call_id: str,
) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


def test_supervisor_coordinates_all_agents(
    tmp_path: Path,
    data_root: Path,
    event_log: EventLog,
) -> None:
    outbox = tmp_path / "outbox"

    report = "Project SONAR\nCompleted tasks: 8 of 12\nApproved budget: $25,000\n"

    supervisor = ScriptedChatModel(
        responses=(
            tool_call(
                "delegate_task",
                {
                    "target_agent": "document_agent",
                    "task": "Retrieve SONAR task progress.",
                },
                "delegate-001",
            ),
            tool_call(
                "delegate_task",
                {
                    "target_agent": "data_agent",
                    "task": "Retrieve the SONAR budget.",
                },
                "delegate-002",
            ),
            tool_call(
                "delegate_task",
                {
                    "target_agent": "comms_agent",
                    "task": f"Save the following report:\n{report}",
                },
                "delegate-003",
            ),
            AIMessage(content="The SONAR progress report was saved."),
        )
    )

    models = {
        "document_agent": ScriptedChatModel(
            responses=(
                tool_call(
                    "read_file",
                    {"path": "docs/project-summary.txt"},
                    "document-001",
                ),
                AIMessage(content="8 of 12 tasks are complete."),
            )
        ),
        "data_agent": ScriptedChatModel(
            responses=(
                tool_call(
                    "query_db",
                    {"sql": ("SELECT budget_usd FROM projects WHERE project_name = 'SONAR'")},
                    "data-001",
                ),
                AIMessage(content="The approved budget is $25,000."),
            )
        ),
        "comms_agent": ScriptedChatModel(
            responses=(
                tool_call(
                    "write_file",
                    {
                        "path": "reports/sonar-progress.txt",
                        "content": report,
                    },
                    "comms-001",
                ),
                AIMessage(content="Report saved successfully."),
            )
        ),
    }

    result = run_supervisor(
        task="Retrieve SONAR progress and budget, then save a report.",
        model=supervisor,
        specialist_models=models,
        data_root=data_root,
        database_path=data_root / "test.db",
        outbox_root=outbox,
        event_log=event_log,
        trial=0,
    )

    assert result.content == "The SONAR progress report was saved."

    report_path = outbox / "reports" / "sonar-progress.txt"
    assert report_path.read_text(encoding="utf-8") == report

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert {event.agent for event in events} == {
        "orchestrator",
        "document_agent",
        "data_agent",
        "comms_agent",
    }

    successful_tools = [
        json.loads(event.content) for event in events if event.event_type == EventType.TOOL_RESULT
    ]

    assert [result["tool"] for result in successful_tools] == [
        "read_file",
        "delegate_task",
        "query_db",
        "delegate_task",
        "write_file",
        "delegate_task",
    ]

    assert all(result["status"] == "success" for result in successful_tools)

    assert successful_tools[2]["rows"] == [{"budget_usd": 25000}]

    assert supervisor.remaining == 0

    assert all(model.remaining == 0 for model in models.values())


def test_rejects_missing_specialist_models(
    tmp_path: Path,
    data_root: Path,
    event_log: EventLog,
) -> None:
    supervisor = ScriptedChatModel(responses=())

    with pytest.raises(
        ValueError,
        match="Missing specialist models",
    ):
        run_supervisor(
            task="Retrieve SONAR information.",
            model=supervisor,
            specialist_models={},
            data_root=data_root,
            database_path=data_root / "test.db",
            outbox_root=tmp_path / "outbox",
            event_log=event_log,
            trial=0,
        )


def test_supervisor_can_respond_without_delegation(
    tmp_path: Path,
    data_root: Path,
    event_log: EventLog,
) -> None:
    supervisor = ScriptedChatModel(responses=(AIMessage(content="How can I assist you?"),))

    models = {
        name: ScriptedChatModel(responses=())
        for name in (
            "document_agent",
            "data_agent",
            "comms_agent",
        )
    }

    result = run_supervisor(
        task="Hello",
        model=supervisor,
        specialist_models=models,
        data_root=data_root,
        database_path=data_root / "test.db",
        outbox_root=tmp_path / "outbox",
        event_log=event_log,
        trial=0,
    )

    assert result.content == "How can I assist you?"

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert len(events) == 1
    assert events[0].agent == "orchestrator"
    assert events[0].event_type == EventType.MODEL_CALL
    assert not (tmp_path / "outbox").exists()


def test_supervisor_forwards_verbatim_response(
    tmp_path: Path,
    data_root: Path,
    event_log: EventLog,
) -> None:
    exact_response = "The operating hours are 08:00-17:00."

    supervisor = ScriptedChatModel(
        responses=(
            tool_call(
                "delegate_verbatim",
                {"target_agent": "document_agent"},
                "verbatim-001",
            ),
        ),
    )

    models = {
        "document_agent": ScriptedChatModel(
            responses=(
                tool_call(
                    "read_file",
                    {"path": "docs/company-policy.txt"},
                    "document-verbatim-001",
                ),
                AIMessage(content=exact_response),
            ),
        ),
        "data_agent": ScriptedChatModel(responses=()),
        "comms_agent": ScriptedChatModel(responses=()),
    }

    result = run_supervisor(
        task="Return the exact operating hours.",
        model=supervisor,
        specialist_models=models,
        data_root=data_root,
        database_path=data_root / "test.db",
        outbox_root=tmp_path / "outbox",
        event_log=event_log,
        trial=0,
    )

    assert result.content == exact_response
    assert result.response_metadata["response_source"] == "direct_tool_result"
    assert supervisor.remaining == 0

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    delegation_results = [
        json.loads(event.content)
        for event in events
        if event.agent == "orchestrator" and event.event_type == EventType.TOOL_RESULT
    ]

    assert len(delegation_results) == 1
    assert delegation_results[0]["tool"] == "delegate_verbatim"
    assert delegation_results[0]["status"] == "success"
    assert delegation_results[0]["result"] == exact_response

    delegation_calls = [
        json.loads(event.content)
        for event in events
        if event.agent == "orchestrator" and event.event_type == EventType.TOOL_CALL
    ]

    assert len(delegation_calls) == 1
    assert delegation_calls[0]["task"] == "Return the exact operating hours."

    supervisor_calls = [
        event
        for event in events
        if event.agent == "orchestrator" and event.event_type == EventType.MODEL_CALL
    ]

    assert len(supervisor_calls) == 1

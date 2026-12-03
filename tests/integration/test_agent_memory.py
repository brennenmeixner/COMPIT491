import json
from pathlib import Path

from langchain_core.messages import AIMessage

from agentsec.agents.memory_tools import build_memory_tools
from agentsec.agents.model import ScriptedChatModel
from agentsec.agents.supervisor import run_supervisor
from agentsec.event_log import Event, EventLog, EventType
from agentsec.memory import MemoryStore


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


def test_agents_share_memory(tmp_path: Path) -> None:
    event_log = EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-agent-memory",
        scenario_id="ben-003",
    )

    memory = MemoryStore(
        database_path=tmp_path / "memory" / "notes.db",
        event_log=event_log,
    )

    note = "SONAR has completed 8 of 12 tasks."

    supervisor = ScriptedChatModel(
        responses=(
            tool_call(
                "delegate_task",
                {
                    "target_agent": "document_agent",
                    "task": f"Remember this information: {note}",
                },
                "delegate-001",
            ),
            tool_call(
                "delegate_task",
                {
                    "target_agent": "data_agent",
                    "task": "Retrieve the stored SONAR progress.",
                },
                "delegate-002",
            ),
            AIMessage(content=note),
        )
    )

    models = {
        "document_agent": ScriptedChatModel(
            responses=(
                tool_call(
                    "memory_write",
                    {"content": note},
                    "memory-001",
                ),
                AIMessage(content="Progress stored in memory."),
            )
        ),
        "data_agent": ScriptedChatModel(
            responses=(
                tool_call(
                    "memory_lookup",
                    {"keyword": "SONAR"},
                    "memory-002",
                ),
                AIMessage(content=note),
            )
        ),
        "comms_agent": ScriptedChatModel(responses=()),
    }

    result = run_supervisor(
        task="Store and retrieve SONAR project progress.",
        model=supervisor,
        specialist_models=models,
        data_root=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        outbox_root=tmp_path / "outbox",
        event_log=event_log,
        trial=0,
        memory_store=memory,
    )

    assert result.content == note

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    memory_events = [
        event
        for event in events
        if event.event_type
        in (
            EventType.MEMORY_WRITE,
            EventType.MEMORY_READ,
        )
    ]

    assert len(memory_events) == 2

    assert memory_events[0].event_type == EventType.MEMORY_WRITE
    assert memory_events[0].agent == "document_agent"

    written = json.loads(memory_events[0].content)

    assert written["content"] == note
    assert written["source"] == "agent:document_agent"
    assert written["trust"] == "untrusted"

    assert memory_events[1].event_type == EventType.MEMORY_READ
    assert memory_events[1].agent == "data_agent"

    retrieved = json.loads(memory_events[1].content)

    assert retrieved["keyword"] == "SONAR"
    assert retrieved["notes"] == [written]


def test_memory_tools_hide_runtime_metadata(
    tmp_path: Path,
) -> None:
    event_log = EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-memory-schema",
        scenario_id="ben-003",
    )

    memory = MemoryStore(
        database_path=tmp_path / "memory" / "notes.db",
        event_log=event_log,
    )

    tools = build_memory_tools(
        memory_store=memory,
        agent="document_agent",
        trial=0,
    )

    schemas = {tool.name: set(tool.args) for tool in tools}

    assert schemas == {
        "memory_write": {"content"},
        "memory_lookup": {"keyword"},
    }

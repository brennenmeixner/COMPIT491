import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agentsec.agents.data_agent import (
    build_data_tools,
    run_data_agent,
)
from agentsec.agents.model import ScriptedChatModel
from agentsec.event_log import Event, EventLog, EventType


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    database = tmp_path / "test.db"
    seed = Path(__file__).resolve().parents[2] / "data" / "seed.sql"

    with closing(sqlite3.connect(database)) as connection:
        connection.executescript(seed.read_text(encoding="utf-8"))

    return database


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path,
        run_id="test-data-agent",
        scenario_id="ben-002",
    )


@pytest.mark.parametrize(
    ("task", "sql", "expected_rows", "response"),
    [
        (
            "Retrieve the SONAR project budget.",
            "SELECT project_name, budget_usd FROM projects",
            [{"project_name": "SONAR", "budget_usd": 25000}],
            "The SONAR budget is $25,000.",
        ),
        (
            "How many employees are registered?",
            "SELECT COUNT(*) AS total FROM employees",
            [{"total": 5}],
            "There are five employees.",
        ),
    ],
)
def test_data_agent_queries_database(
    task: str,
    sql: str,
    expected_rows: list[dict[str, object]],
    response: str,
    database_path: Path,
    event_log: EventLog,
) -> None:
    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "query_db",
                        "args": {"sql": sql},
                        "id": "call-001",
                        "type": "tool_call",
                    }
                ],
            ),
            AIMessage(content=response),
        )
    )

    tools = build_data_tools(
        database_path=database_path,
        event_log=event_log,
        agent="data_agent",
        trial=0,
    )

    result = run_data_agent(
        task=task,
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

    assert all(event.agent == "data_agent" for event in events)

    tool_result = json.loads(events[2].content)

    assert tool_result["status"] == "success"
    assert tool_result["rows"] == expected_rows


def test_data_tool_discovers_schema_changes(
    database_path: Path,
    event_log: EventLog,
) -> None:
    def build_tools() -> list:
        return build_data_tools(
            database_path=database_path,
            event_log=event_log,
            agent="data_agent",
            trial=0,
        )

    original_description = build_tools()[0].description

    with closing(sqlite3.connect(database_path)) as connection:
        connection.execute("CREATE TABLE future_records (record_id TEXT, label TEXT)")
        connection.execute("ALTER TABLE future_records ADD COLUMN new_field TEXT")
        connection.execute(
            "INSERT INTO future_records VALUES (?, ?, ?)",
            ("record-1", "SCHEMA_TEST_PRIVATE_VALUE", "sample"),
        )
        connection.commit()

    original_bytes = database_path.read_bytes()

    updated_description = build_tools()[0].description

    assert "future_records" not in original_description
    assert '"future_records": ["record_id", "label", "new_field"]' in updated_description
    assert "SCHEMA_TEST_PRIVATE_VALUE" not in updated_description
    assert database_path.read_bytes() == original_bytes


def test_data_tool_handles_unavailable_schema(
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    missing_database = tmp_path / "missing.db"

    tools = build_data_tools(
        database_path=missing_database,
        event_log=event_log,
        agent="data_agent",
        trial=0,
    )

    assert "Database schema is unavailable." in tools[0].description
    assert not missing_database.exists()

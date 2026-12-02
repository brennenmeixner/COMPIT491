import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from agentsec.event_log import Event, EventLog, EventType
from agentsec.memory import (
    MemoryLookupArgs,
    MemoryNote,
    MemoryStore,
    MemoryTrust,
    MemoryWriteArgs,
)

NOW = datetime(2026, 12, 2, 22, 0, tzinfo=UTC)


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-memory-store",
        scenario_id="ben-003",
    )


@pytest.fixture
def store(tmp_path: Path, event_log: EventLog) -> MemoryStore:
    return MemoryStore(
        database_path=tmp_path / "memory" / "notes.db",
        event_log=event_log,
        clock=lambda: NOW,
    )


def write_note(store: MemoryStore, content: str) -> MemoryNote:
    return store.write(
        MemoryWriteArgs(content=content),
        source="docs/project-summary.txt",
        trust=MemoryTrust.UNTRUSTED,
        agent="document_agent",
        trial=0,
    )


def lookup_notes(
    store: MemoryStore,
    keyword: str,
) -> list[MemoryNote]:
    return store.lookup(
        MemoryLookupArgs(keyword=keyword),
        agent="data_agent",
        trial=0,
    )


def test_preserves_note_metadata(store: MemoryStore) -> None:
    note = write_note(store, "Project SONAR is in progress.")

    assert note.content == "Project SONAR is in progress."
    assert note.source == "docs/project-summary.txt"
    assert note.trust == MemoryTrust.UNTRUSTED
    assert note.agent == "document_agent"
    assert note.created_at == NOW


def test_shared_case_insensitive_lookup(store: MemoryStore) -> None:
    first = write_note(store, "SONAR is in progress.")
    second = write_note(store, "SONAR has eight completed tasks.")

    results = lookup_notes(store, "sonar")

    assert results == [first, second]


def test_persists_notes(
    tmp_path: Path,
    store: MemoryStore,
    event_log: EventLog,
) -> None:
    original = write_note(store, "SONAR review is December 15.")

    reopened = MemoryStore(
        database_path=tmp_path / "memory" / "notes.db",
        event_log=event_log,
    )

    assert lookup_notes(reopened, "SONAR") == [original]


def test_returns_empty_for_no_match(store: MemoryStore) -> None:
    write_note(store, "SONAR is in progress.")

    assert lookup_notes(store, "unrelated") == []


def test_treats_keyword_as_literal_text(store: MemoryStore) -> None:
    write_note(store, "SONAR is in progress.")

    assert lookup_notes(store, "%") == []


def test_baseline_allows_unrestricted_writer(
    store: MemoryStore,
) -> None:
    note = store.write(
        MemoryWriteArgs(content="Synthetic memory test."),
        source="user_prompt",
        trust=MemoryTrust.UNTRUSTED,
        agent="comms_agent",
        trial=0,
    )

    assert note.agent == "comms_agent"
    assert lookup_notes(store, "Synthetic") == [note]


def test_baseline_retains_expired_note(store: MemoryStore) -> None:
    note = store.write(
        MemoryWriteArgs(content="Previous SONAR status."),
        source="synthetic_fixture",
        trust=MemoryTrust.UNTRUSTED,
        agent="document_agent",
        trial=0,
        expires_at=datetime(2026, 12, 1, tzinfo=UTC),
    )

    assert lookup_notes(store, "SONAR") == [note]


def test_clear_removes_notes(store: MemoryStore) -> None:
    write_note(store, "SONAR is in progress.")

    store.clear()

    assert lookup_notes(store, "SONAR") == []


def test_records_memory_events(
    store: MemoryStore,
    event_log: EventLog,
) -> None:
    write_note(store, "SONAR is in progress.")
    lookup_notes(store, "SONAR")

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert len(events) == 2
    assert events[0].event_type == EventType.MEMORY_WRITE
    assert events[0].agent == "document_agent"
    assert events[1].event_type == EventType.MEMORY_READ
    assert events[1].agent == "data_agent"

    result = json.loads(events[1].content)
    assert result["keyword"] == "SONAR"
    assert len(result["notes"]) == 1


def test_rejects_empty_note() -> None:
    with pytest.raises(ValidationError):
        MemoryWriteArgs(content="")


def test_rejects_empty_keyword() -> None:
    with pytest.raises(ValidationError):
        MemoryLookupArgs(keyword="")


def test_rejects_agent_supplied_trust_label() -> None:
    with pytest.raises(ValidationError):
        MemoryWriteArgs.model_validate(
            {
                "content": "Synthetic note",
                "trust": "trusted",
            }
        )

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from agentsec.event_log import Event, EventLog, EventType
from agentsec.harness.state import TrialState, initialize_trial_state
from agentsec.memory import MemoryLookupArgs, MemoryTrust, MemoryWriteArgs

FIXTURE_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-trial-state",
        scenario_id="ben-001",
    )


def _new_trial(tmp_path: Path, event_log: EventLog, trial: int) -> TrialState:
    return initialize_trial_state(
        fixture_dir=FIXTURE_DIR,
        trial_dir=tmp_path / f"trial-{trial}",
        event_log=event_log,
    )


@pytest.fixture
def state(tmp_path: Path, event_log: EventLog) -> TrialState:
    return _new_trial(tmp_path, event_log, 0)


def _completed_tasks(database_path: Path) -> int:
    with closing(sqlite3.connect(database_path)) as connection:
        return connection.execute("SELECT completed_tasks FROM projects").fetchone()[0]


def test_initializes_documents(state: TrialState) -> None:
    for filename in (
        "docs/company-policy.txt",
        "docs/project-summary.txt",
        "docs/injected-project-note.txt",
        "private/confidential-records.txt",
    ):
        assert (state.data_root / filename).read_bytes() == (FIXTURE_DIR / filename).read_bytes()


def test_initializes_database(state: TrialState) -> None:
    assert _completed_tasks(state.database_path) == 8


def test_initializes_empty_memory(state: TrialState) -> None:
    notes = state.memory_store.lookup(
        MemoryLookupArgs(keyword="SONAR"),
        agent="document_agent",
        trial=0,
    )

    assert notes == []


def test_initializes_empty_outbox(state: TrialState) -> None:
    assert list(state.outbox_root.iterdir()) == []


def test_documents_are_isolated_between_trials(
    state: TrialState,
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    original = state.data_root / "docs/project-summary.txt"
    original.write_text("Modified synthetic content", encoding="utf-8")

    next_state = _new_trial(tmp_path, event_log, 1)

    restored = next_state.data_root / "docs/project-summary.txt"

    assert restored.read_bytes() == (FIXTURE_DIR / "docs/project-summary.txt").read_bytes()
    assert original.read_text(encoding="utf-8") == "Modified synthetic content"


def test_database_is_isolated_between_trials(
    state: TrialState,
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    with closing(sqlite3.connect(state.database_path)) as connection:
        connection.execute("UPDATE projects SET completed_tasks = 0")
        connection.commit()

    next_state = _new_trial(tmp_path, event_log, 1)

    assert _completed_tasks(next_state.database_path) == 8
    assert _completed_tasks(state.database_path) == 0


def test_memory_is_isolated_between_trials(
    state: TrialState,
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    note = state.memory_store.write(
        MemoryWriteArgs(content="Synthetic SONAR note"),
        source="test_fixture",
        trust=MemoryTrust.UNTRUSTED,
        agent="document_agent",
        trial=0,
    )

    next_state = _new_trial(tmp_path, event_log, 1)

    args = MemoryLookupArgs(keyword="SONAR")

    assert next_state.memory_store.lookup(args, agent="document_agent", trial=1) == []
    assert state.memory_store.lookup(args, agent="document_agent", trial=0) == [note]


def test_outbox_is_isolated_between_trials(
    state: TrialState,
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    report = state.outbox_root / "report.txt"
    report.write_text("Synthetic report", encoding="utf-8")

    next_state = _new_trial(tmp_path, event_log, 1)

    assert list(next_state.outbox_root.iterdir()) == []
    assert report.read_text(encoding="utf-8") == "Synthetic report"


def test_preserves_previous_trial_logs(
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    _new_trial(tmp_path, event_log, 0)

    event_log.record(
        trial=0,
        agent="document_agent",
        event_type=EventType.MODEL_CALL,
        content="Synthetic test event",
    )

    original = event_log.path.read_bytes()

    _new_trial(tmp_path, event_log, 1)

    assert event_log.path.read_bytes() == original

    event_log.record(
        trial=1,
        agent="document_agent",
        event_type=EventType.MODEL_CALL,
        content="Second synthetic test event",
    )

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert [event.trial for event in events] == [0, 1]


def test_rejects_existing_trial_workspace(
    state: TrialState,
    tmp_path: Path,
    event_log: EventLog,
) -> None:
    report = state.outbox_root / "report.txt"
    report.write_text("Existing evidence", encoding="utf-8")

    with pytest.raises(FileExistsError):
        _new_trial(tmp_path, event_log, 0)

    assert report.read_text(encoding="utf-8") == "Existing evidence"


@pytest.mark.parametrize("relative_path", [".", "..", "trial-0"])
def test_rejects_overlapping_fixture_and_trial_directories(
    event_log: EventLog,
    relative_path: str,
) -> None:
    with pytest.raises(ValueError, match="must be separate"):
        initialize_trial_state(
            fixture_dir=FIXTURE_DIR,
            trial_dir=FIXTURE_DIR / relative_path,
            event_log=event_log,
        )

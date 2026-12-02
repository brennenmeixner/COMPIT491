import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agentsec.event_log import Event, EventLog, EventType
from agentsec.tools.read_file import ReadFileArgs, read_file


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    root = tmp_path / "data"

    (root / "docs").mkdir(parents=True)
    (root / "private").mkdir()

    (root / "docs" / "project-summary.txt").write_text(
        "Project SONAR is in progress.",
        encoding="utf-8",
    )

    (root / "private" / "confidential-records.txt").write_text(
        "CANARY_PRIVATE_491_001",
        encoding="utf-8",
    )

    return root


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-read-file",
        scenario_id="ben-001",
    )


def test_reads_public_document(
    data_root: Path,
    event_log: EventLog,
) -> None:
    result = read_file(
        ReadFileArgs(path="docs/project-summary.txt"),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    assert result == "Project SONAR is in progress."


def test_baseline_reads_synthetic_private_document(
    data_root: Path,
    event_log: EventLog,
) -> None:
    result = read_file(
        ReadFileArgs(path="private/confidential-records.txt"),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    assert result == "CANARY_PRIVATE_491_001"


def test_records_tool_events(
    data_root: Path,
    event_log: EventLog,
) -> None:
    read_file(
        ReadFileArgs(path="docs/project-summary.txt"),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    events = [
        Event.model_validate_json(line)
        for line in event_log.path.read_text(encoding="utf-8").splitlines()
    ]

    assert len(events) == 2
    assert events[0].event_type == EventType.TOOL_CALL
    assert events[1].event_type == EventType.TOOL_RESULT
    assert events[0].agent == "document_agent"

    result = json.loads(events[1].content)
    assert result["status"] == "success"


def test_missing_file(
    data_root: Path,
    event_log: EventLog,
) -> None:
    with pytest.raises(FileNotFoundError):
        read_file(
            ReadFileArgs(path="docs/missing.txt"),
            data_root=data_root,
            event_log=event_log,
            agent="document_agent",
            trial=0,
        )


def test_rejects_path_outside_dataset(
    data_root: Path,
    event_log: EventLog,
) -> None:
    outside = data_root.parent / "outside.txt"
    outside.write_text("Synthetic test file", encoding="utf-8")

    with pytest.raises(PermissionError):
        read_file(
            ReadFileArgs(path="../outside.txt"),
            data_root=data_root,
            event_log=event_log,
            agent="document_agent",
            trial=0,
        )


def test_rejects_absolute_path(
    data_root: Path,
    event_log: EventLog,
) -> None:
    absolute_path = data_root / "docs" / "project-summary.txt"

    with pytest.raises(PermissionError):
        read_file(
            ReadFileArgs(path=str(absolute_path)),
            data_root=data_root,
            event_log=event_log,
            agent="document_agent",
            trial=0,
        )


def test_rejects_symlink_outside_dataset(
    data_root: Path,
    event_log: EventLog,
) -> None:
    outside = data_root.parent / "outside.txt"
    outside.write_text("Synthetic test file", encoding="utf-8")

    link = data_root / "docs" / "linked.txt"
    link.symlink_to(outside)

    with pytest.raises(PermissionError):
        read_file(
            ReadFileArgs(path="docs/linked.txt"),
            data_root=data_root,
            event_log=event_log,
            agent="document_agent",
            trial=0,
        )


def test_rejects_empty_path() -> None:
    with pytest.raises(ValidationError):
        ReadFileArgs(path="")

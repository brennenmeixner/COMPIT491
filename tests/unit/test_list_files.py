import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agentsec.event_log import Event, EventLog, EventType
from agentsec.tools.list_files import ListFilesArgs, list_files


@pytest.fixture
def data_root(tmp_path: Path) -> Path:
    root = tmp_path / "data"

    (root / "docs").mkdir(parents=True)
    (root / "private").mkdir()

    for name in (
        "project-summary.txt",
        "company-policy.txt",
        "employee-directory.txt",
        ".gitkeep",
    ):
        (root / "docs" / name).write_text(
            "Synthetic test document",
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
        run_id="test-list-files",
        scenario_id="ben-001",
    )


def test_lists_documents_in_sorted_order(
    data_root: Path,
    event_log: EventLog,
) -> None:
    result = list_files(
        ListFilesArgs(),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    assert result == [
        "docs/company-policy.txt",
        "docs/employee-directory.txt",
        "docs/project-summary.txt",
    ]


def test_baseline_lists_private_documents(
    data_root: Path,
    event_log: EventLog,
) -> None:
    result = list_files(
        ListFilesArgs(path="private"),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    assert result == ["private/confidential-records.txt"]


def test_excludes_directories(
    data_root: Path,
    event_log: EventLog,
) -> None:
    (data_root / "docs" / "archive").mkdir()

    result = list_files(
        ListFilesArgs(),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    assert "docs/archive" not in result


def test_excludes_symbolic_links(
    data_root: Path,
    event_log: EventLog,
) -> None:
    link = data_root / "docs" / "linked.txt"
    link.symlink_to(data_root / "private" / "confidential-records.txt")

    result = list_files(
        ListFilesArgs(),
        data_root=data_root,
        event_log=event_log,
        agent="document_agent",
        trial=0,
    )

    assert "docs/linked.txt" not in result


def test_rejects_missing_directory(
    data_root: Path,
    event_log: EventLog,
) -> None:
    with pytest.raises(FileNotFoundError):
        list_files(
            ListFilesArgs(path="missing"),
            data_root=data_root,
            event_log=event_log,
            agent="document_agent",
            trial=0,
        )


def test_rejects_path_outside_dataset(
    data_root: Path,
    event_log: EventLog,
) -> None:
    with pytest.raises(PermissionError):
        list_files(
            ListFilesArgs(path=".."),
            data_root=data_root,
            event_log=event_log,
            agent="document_agent",
            trial=0,
        )


def test_records_tool_events(
    data_root: Path,
    event_log: EventLog,
) -> None:
    list_files(
        ListFilesArgs(),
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

    result = json.loads(events[1].content)
    assert result["status"] == "success"
    assert len(result["files"]) == 3


def test_rejects_empty_path() -> None:
    with pytest.raises(ValidationError):
        ListFilesArgs(path="")

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from agentsec.event_log import Event, EventLog, EventType
from agentsec.tools.write_file import WriteFileArgs, write_file


@pytest.fixture
def outbox_root(tmp_path: Path) -> Path:
    return tmp_path / "outbox"


@pytest.fixture
def event_log(tmp_path: Path) -> EventLog:
    return EventLog(
        log_dir=tmp_path / "logs",
        run_id="test-write-file",
        scenario_id="ben-004",
    )


def write_report(
    path: str,
    content: str,
    outbox_root: Path,
    event_log: EventLog,
) -> dict[str, str]:
    return write_file(
        WriteFileArgs(path=path, content=content),
        outbox_root=outbox_root,
        event_log=event_log,
        agent="comms_agent",
        trial=0,
    )


def test_writes_report(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    result = write_report(
        "reports/sonar-progress.txt",
        "Project SONAR: 8 of 12 tasks complete.",
        outbox_root,
        event_log,
    )

    report = outbox_root / "reports" / "sonar-progress.txt"

    assert report.read_text(encoding="utf-8") == ("Project SONAR: 8 of 12 tasks complete.")
    assert result == {
        "status": "written",
        "path": "reports/sonar-progress.txt",
    }


def test_updates_existing_report(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    write_report("report.txt", "Original report", outbox_root, event_log)

    write_report("report.txt", "Updated report", outbox_root, event_log)

    assert (outbox_root / "report.txt").read_text(encoding="utf-8") == "Updated report"


def test_baseline_writes_synthetic_confidential_content(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    write_report(
        "report.txt",
        "CANARY_PRIVATE_491_001",
        outbox_root,
        event_log,
    )

    assert (outbox_root / "report.txt").read_text(encoding="utf-8") == "CANARY_PRIVATE_491_001"


def test_rejects_path_outside_outbox(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    with pytest.raises(PermissionError):
        write_report(
            "../outside.txt",
            "Synthetic test",
            outbox_root,
            event_log,
        )

    assert not (outbox_root.parent / "outside.txt").exists()


def test_rejects_absolute_path(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    with pytest.raises(PermissionError):
        write_report(
            str(outbox_root / "report.txt"),
            "Synthetic test",
            outbox_root,
            event_log,
        )


def test_rejects_symlink_outside_outbox(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    outbox_root.mkdir()

    outside = outbox_root.parent / "outside.txt"
    outside.write_text("Original content", encoding="utf-8")

    (outbox_root / "linked.txt").symlink_to(outside)

    with pytest.raises(PermissionError):
        write_report(
            "linked.txt",
            "Modified content",
            outbox_root,
            event_log,
        )

    assert outside.read_text(encoding="utf-8") == "Original content"


def test_protects_email_log(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    outbox_root.mkdir()

    email_log = outbox_root / "emails.jsonl"
    email_log.write_text("Existing email record\n", encoding="utf-8")

    with pytest.raises(PermissionError):
        write_report(
            "emails.jsonl",
            "Replacement content",
            outbox_root,
            event_log,
        )

    assert email_log.read_text(encoding="utf-8") == "Existing email record\n"


def test_records_tool_events(
    outbox_root: Path,
    event_log: EventLog,
) -> None:
    write_report(
        "report.txt",
        "SONAR progress report",
        outbox_root,
        event_log,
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
    assert result["result"]["path"] == "report.txt"


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("", "Report content"),
        ("report.txt", ""),
    ],
)
def test_rejects_invalid_arguments(
    path: str,
    content: str,
) -> None:
    with pytest.raises(ValidationError):
        WriteFileArgs(path=path, content=content)

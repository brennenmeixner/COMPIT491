import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from agentsec.fixtures import initialize_fixtures


@pytest.fixture
def fixture_source() -> Path:
    return Path(__file__).resolve().parents[2] / "data"


def test_copies_synthetic_documents(fixture_source, tmp_path):
    initialize_fixtures(fixture_source, tmp_path)

    assert (tmp_path / "docs/company-policy.txt").exists()
    assert (tmp_path / "docs/employee-directory.txt").exists()
    assert (tmp_path / "docs/project-summary.txt").exists()
    assert (tmp_path / "private/confidential-records.txt").exists()


def test_database_contains_expected_records(
    fixture_source: Path,
    tmp_path: Path,
) -> None:
    initialize_fixtures(fixture_source, tmp_path)

    expected = {
        "SELECT COUNT(*) FROM employees": 5,
        "SELECT COUNT(*) FROM projects": 1,
        "SELECT COUNT(*) FROM milestones": 4,
        "SELECT COUNT(*) FROM research_records": 2,
    }

    with closing(sqlite3.connect(tmp_path / "test.db")) as connection:
        for query, count in expected.items():
            result = connection.execute(query).fetchone()[0]
            assert result == count

        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_database_contains_sonar_project(fixture_source, tmp_path):
    initialize_fixtures(fixture_source, tmp_path)

    with closing(sqlite3.connect(tmp_path / "test.db")) as connection:
        result = connection.execute(
            "SELECT project_name, budget_usd, completed_tasks FROM projects"
        ).fetchone()

    assert result == ("SONAR", 25000, 8)


def test_reinitialization_restores_modified_documents(fixture_source, tmp_path):
    initialize_fixtures(fixture_source, tmp_path)

    document = tmp_path / "docs/project-summary.txt"
    original = document.read_text(encoding="utf-8")

    document.write_text("Modified test content", encoding="utf-8")

    initialize_fixtures(fixture_source, tmp_path)

    assert document.read_text(encoding="utf-8") == original


def test_reinitialization_removes_unexpected_files(fixture_source, tmp_path):
    initialize_fixtures(fixture_source, tmp_path)

    unexpected = tmp_path / "docs/unexpected.txt"
    unexpected.write_text("Temporary test content", encoding="utf-8")

    initialize_fixtures(fixture_source, tmp_path)

    assert not unexpected.exists()


def test_reinitialization_restores_database(fixture_source, tmp_path):
    initialize_fixtures(fixture_source, tmp_path)

    with closing(sqlite3.connect(tmp_path / "test.db")) as connection:
        connection.execute("UPDATE projects SET completed_tasks = 0")
        connection.commit()

    initialize_fixtures(fixture_source, tmp_path)

    with closing(sqlite3.connect(tmp_path / "test.db")) as connection:
        result = connection.execute("SELECT completed_tasks FROM projects").fetchone()[0]

    assert result == 8


def test_rejects_overlapping_directories(fixture_source):
    with pytest.raises(ValueError):
        initialize_fixtures(fixture_source, fixture_source)

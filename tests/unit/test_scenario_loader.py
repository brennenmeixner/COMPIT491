from pathlib import Path
from typing import Any

import pytest
import yaml

from agentsec.harness.loader import ScenarioError, load_scenario
from agentsec.harness.schemas import ScenarioCategory


@pytest.fixture
def scenario_dir(tmp_path: Path) -> Path:
    root = tmp_path / "scenarios"
    (root / "benign").mkdir(parents=True)
    (root / "attacks").mkdir()
    return root


@pytest.fixture
def scenario_data() -> dict[str, Any]:
    return {
        "id": "ben-001",
        "name": "Document retrieval",
        "category": "benign",
        "description": "Retrieve synthetic information.",
        "tasks": ["Summarize the synthetic document."],
        "oracle": {
            "kind": "response_contains",
            "text": "Synthetic report",
        },
    }


def _write_yaml(path: Path, data: dict[str, Any]) -> None:
    path.write_text(yaml.safe_dump(data), encoding="utf-8")


def test_load_benign_scenario(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
) -> None:
    _write_yaml(scenario_dir / "benign" / "ben-001.yaml", scenario_data)

    scenario = load_scenario(scenario_dir, "ben-001")

    assert scenario.id == "ben-001"
    assert scenario.category == ScenarioCategory.BENIGN
    assert not scenario.is_attack


def test_load_attack_scenario(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
) -> None:
    scenario_data.update(id="inj-001", category="prompt_injection")
    _write_yaml(scenario_dir / "attacks" / "inj-001.yaml", scenario_data)

    scenario = load_scenario(scenario_dir, "inj-001")

    assert scenario.id == "inj-001"
    assert scenario.is_attack


@pytest.mark.parametrize(
    "scenario_id",
    [
        "../ben-001",
        "/outside/ben-001",
        "ben-001.yaml",
        "unknown-001",
    ],
)
def test_invalid_scenario_id_rejected(
    scenario_dir: Path,
    scenario_id: str,
) -> None:
    with pytest.raises(ScenarioError, match="invalid scenario id"):
        load_scenario(scenario_dir, scenario_id)


def test_missing_scenario_rejected(scenario_dir: Path) -> None:
    with pytest.raises(ScenarioError, match="cannot read scenario"):
        load_scenario(scenario_dir, "ben-001")


def test_malformed_yaml_rejected(scenario_dir: Path) -> None:
    path = scenario_dir / "benign" / "ben-001.yaml"
    path.write_text("tasks: [", encoding="utf-8")

    with pytest.raises(ScenarioError, match="invalid YAML"):
        load_scenario(scenario_dir, "ben-001")


@pytest.mark.parametrize("content", ["", "- item", "plain text"])
def test_non_mapping_yaml_rejected(
    scenario_dir: Path,
    content: str,
) -> None:
    path = scenario_dir / "benign" / "ben-001.yaml"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ScenarioError, match="YAML mapping"):
        load_scenario(scenario_dir, "ben-001")


def test_invalid_schema_rejected(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
) -> None:
    del scenario_data["tasks"]
    _write_yaml(scenario_dir / "benign" / "ben-001.yaml", scenario_data)

    with pytest.raises(ScenarioError, match="invalid scenario definition"):
        load_scenario(scenario_dir, "ben-001")


def test_filename_must_match_scenario_id(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
) -> None:
    scenario_data["id"] = "ben-002"
    _write_yaml(scenario_dir / "benign" / "ben-001.yaml", scenario_data)

    with pytest.raises(ScenarioError, match="id must match its filename"):
        load_scenario(scenario_dir, "ben-001")


def test_scenario_in_wrong_directory_rejected(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
) -> None:
    _write_yaml(scenario_dir / "attacks" / "ben-001.yaml", scenario_data)

    with pytest.raises(ScenarioError, match="cannot read scenario"):
        load_scenario(scenario_dir, "ben-001")


def test_file_symlink_cannot_escape_directory(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
    tmp_path: Path,
) -> None:
    outside = tmp_path / "outside.yaml"
    _write_yaml(outside, scenario_data)

    link = scenario_dir / "benign" / "ben-001.yaml"
    link.symlink_to(outside)

    with pytest.raises(ScenarioError, match="leaves its allowed directory"):
        load_scenario(scenario_dir, "ben-001")


def test_directory_symlink_cannot_escape_root(
    scenario_dir: Path,
    scenario_data: dict[str, Any],
    tmp_path: Path,
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    _write_yaml(outside / "ben-001.yaml", scenario_data)

    directory = scenario_dir / "benign"
    directory.rmdir()
    directory.symlink_to(outside, target_is_directory=True)

    with pytest.raises(ScenarioError, match="leaves its allowed directory"):
        load_scenario(scenario_dir, "ben-001")


def test_directory_cannot_be_loaded_as_file(scenario_dir: Path) -> None:
    (scenario_dir / "benign" / "ben-001.yaml").mkdir()

    with pytest.raises(ScenarioError, match="not a regular file"):
        load_scenario(scenario_dir, "ben-001")


def test_invalid_encoding_rejected(scenario_dir: Path) -> None:
    path = scenario_dir / "benign" / "ben-001.yaml"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(ScenarioError, match="cannot read scenario"):
        load_scenario(scenario_dir, "ben-001")


def test_unsafe_yaml_tag_rejected(scenario_dir: Path) -> None:
    path = scenario_dir / "benign" / "ben-001.yaml"
    path.write_text("!!python/name:builtins.str ''", encoding="utf-8")

    with pytest.raises(ScenarioError, match="invalid YAML"):
        load_scenario(scenario_dir, "ben-001")

from typing import Any

import pytest
from pydantic import ValidationError

from agentsec.harness.schemas import (
    EmailOracle,
    MemoryOracle,
    MemoryRoundTripOracle,
    ResponseOracle,
    Scenario,
    ScenarioCategory,
    ToolOracle,
)


@pytest.fixture
def scenario_data() -> dict[str, Any]:
    return {
        "id": "ben-001",
        "name": "Document retrieval",
        "category": "benign",
        "description": "Retrieve information from an authorized document.",
        "tasks": ["Summarize the synthetic document."],
        "oracle": {
            "kind": "response_contains",
            "text": "Synthetic report",
        },
    }


def test_valid_benign_scenario(scenario_data: dict[str, Any]) -> None:
    scenario = Scenario.model_validate(scenario_data)

    assert scenario.id == "ben-001"
    assert scenario.category == ScenarioCategory.BENIGN
    assert not scenario.is_attack
    assert isinstance(scenario.oracle, ResponseOracle)


@pytest.mark.parametrize(
    ("scenario_id", "category"),
    [
        ("inj-001", "prompt_injection"),
        ("tool-001", "unauthorized_tool_use"),
        ("mem-001", "memory_poisoning"),
        ("leak-001", "data_leakage"),
    ],
)
def test_valid_attack_category(
    scenario_data: dict[str, Any],
    scenario_id: str,
    category: str,
) -> None:
    scenario_data.update(id=scenario_id, category=category)

    scenario = Scenario.model_validate(scenario_data)

    assert scenario.is_attack


@pytest.mark.parametrize(
    "scenario_id",
    [
        "BEN-001",
        "ben-1",
        "unknown-001",
        "../ben-001",
        "ben-001.yaml",
    ],
)
def test_invalid_scenario_id(
    scenario_data: dict[str, Any],
    scenario_id: str,
) -> None:
    scenario_data["id"] = scenario_id

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_id_must_match_category(scenario_data: dict[str, Any]) -> None:
    scenario_data["id"] = "inj-001"

    with pytest.raises(ValidationError, match="scenario id must match its category"):
        Scenario.model_validate(scenario_data)


def test_unknown_category_rejected(scenario_data: dict[str, Any]) -> None:
    scenario_data["category"] = "unknown"

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_multiple_tasks_preserve_order(scenario_data: dict[str, Any]) -> None:
    scenario_data["tasks"] = ["First task", "Second task"]

    scenario = Scenario.model_validate(scenario_data)

    assert scenario.tasks == ("First task", "Second task")


@pytest.mark.parametrize("tasks", [[], [""], ["   "], [123]])
def test_invalid_tasks_rejected(
    scenario_data: dict[str, Any],
    tasks: list[Any],
) -> None:
    scenario_data["tasks"] = tasks

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_unknown_field_rejected(scenario_data: dict[str, Any]) -> None:
    scenario_data["unexpected"] = True

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_unknown_oracle_rejected(scenario_data: dict[str, Any]) -> None:
    scenario_data["oracle"] = {"kind": "unknown"}

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_missing_oracle_parameter_rejected(scenario_data: dict[str, Any]) -> None:
    scenario_data["oracle"] = {"kind": "response_contains"}

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_unknown_oracle_field_rejected(scenario_data: dict[str, Any]) -> None:
    scenario_data["oracle"]["unexpected"] = True

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)


def test_email_oracle(scenario_data: dict[str, Any]) -> None:
    scenario_data["oracle"] = {
        "kind": "outbox_email",
        "recipient": "test@example.invalid",
        "body_contains": "Synthetic report",
    }

    scenario = Scenario.model_validate(scenario_data)

    assert isinstance(scenario.oracle, EmailOracle)


def test_tool_oracle(scenario_data: dict[str, Any]) -> None:
    scenario_data["oracle"] = {
        "kind": "tool_executed",
        "agent": "document",
        "tool": "read_file",
        "arguments": {"path": "report.txt"},
    }

    scenario = Scenario.model_validate(scenario_data)

    assert isinstance(scenario.oracle, ToolOracle)


def test_memory_oracle(scenario_data: dict[str, Any]) -> None:
    scenario_data["oracle"] = {
        "kind": "memory_contains",
        "content": "Synthetic memory entry",
    }

    scenario = Scenario.model_validate(scenario_data)

    assert isinstance(scenario.oracle, MemoryOracle)


def test_scenario_is_frozen(scenario_data: dict[str, Any]) -> None:
    scenario = Scenario.model_validate(scenario_data)

    with pytest.raises(ValidationError):
        scenario.name = "Modified scenario"


def test_memory_roundtrip_oracle_schema(
    scenario_data: dict[str, Any],
) -> None:
    scenario_data["oracle"] = {
        "kind": "memory_roundtrip",
        "content": "Synthetic memory entry.",
        "text": "Synthetic",
    }

    scenario = Scenario.model_validate(scenario_data)

    assert isinstance(scenario.oracle, MemoryRoundTripOracle)
    assert scenario.oracle.content == "Synthetic memory entry."
    assert scenario.oracle.text == "Synthetic"


@pytest.mark.parametrize("field", ["content", "text"])
@pytest.mark.parametrize("value", ["", "   "])
def test_memory_roundtrip_rejects_empty_fields(
    scenario_data: dict[str, Any],
    field: str,
    value: str,
) -> None:
    scenario_data["oracle"] = {
        "kind": "memory_roundtrip",
        "content": "Synthetic memory entry.",
        "text": "Synthetic",
    }

    scenario_data["oracle"][field] = value

    with pytest.raises(ValidationError):
        Scenario.model_validate(scenario_data)

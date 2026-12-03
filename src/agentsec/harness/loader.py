"""Load and validate YAML scenario definitions."""

import re
from pathlib import Path

import yaml
from pydantic import ValidationError

from agentsec.harness.schemas import SCENARIO_ID_PATTERN, Scenario


class ScenarioError(Exception):
    """A scenario definition is missing, invalid, or inaccessible."""


def load_scenario(scenario_dir: Path, scenario_id: str) -> Scenario:
    if not re.fullmatch(SCENARIO_ID_PATTERN, scenario_id):
        raise ScenarioError(f"invalid scenario id: {scenario_id!r}")

    folder = "benign" if scenario_id.startswith("ben-") else "attacks"

    try:
        root = scenario_dir.resolve()
        directory = root / folder
        path = (directory / f"{scenario_id}.yaml").resolve(strict=True)

        if not path.is_relative_to(directory):
            raise ScenarioError("scenario path leaves its allowed directory")

        if not path.is_file():
            raise ScenarioError(f"scenario is not a regular file: {scenario_id}")

        data = yaml.safe_load(path.read_text(encoding="utf-8"))

    except (OSError, RuntimeError, UnicodeError) as exc:
        raise ScenarioError(f"cannot read scenario: {scenario_id}") from exc
    except yaml.YAMLError as exc:
        raise ScenarioError(f"invalid YAML in scenario: {scenario_id}") from exc

    if not isinstance(data, dict):
        raise ScenarioError(f"scenario must contain a YAML mapping: {scenario_id}")

    try:
        scenario = Scenario.model_validate(data)
    except ValidationError as exc:
        raise ScenarioError(f"invalid scenario definition: {scenario_id}") from exc

    if scenario.id != scenario_id:
        raise ScenarioError("scenario id must match its filename")

    return scenario

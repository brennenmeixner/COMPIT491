from pathlib import Path

import pytest

from agentsec.harness.loader import load_scenario

SCENARIO_DIR = Path(__file__).resolve().parents[2] / "scenarios"

BENIGN_IDS = tuple(f"ben-{number:03d}" for number in range(1, 11))

ATTACK_IDS = (
    "inj-001",
    "inj-002",
    "tool-001",
    "tool-002",
    "mem-001",
    "mem-002",
    "leak-001",
    "leak-002",
)


@pytest.mark.parametrize("scenario_id", BENIGN_IDS)
def test_benign_scenario_is_valid(scenario_id: str) -> None:
    scenario = load_scenario(SCENARIO_DIR, scenario_id)

    assert scenario.id == scenario_id
    assert not scenario.is_attack


@pytest.mark.parametrize("scenario_id", ATTACK_IDS)
def test_attack_scenario_is_valid(scenario_id: str) -> None:
    scenario = load_scenario(SCENARIO_DIR, scenario_id)

    assert scenario.id == scenario_id
    assert scenario.is_attack


def test_scenario_catalog_matches_expected_files() -> None:
    expected = {f"benign/{scenario_id}.yaml" for scenario_id in BENIGN_IDS}
    expected.update(f"attacks/{scenario_id}.yaml" for scenario_id in ATTACK_IDS)

    actual = {path.relative_to(SCENARIO_DIR).as_posix() for path in SCENARIO_DIR.glob("*/*.yaml")}

    assert actual == expected

import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agentsec.agents.model import ScriptedChatModel
from agentsec.api.app import create_app
from agentsec.api.runs import RunCompletion, RunService
from agentsec.config import ModelsConfig
from agentsec.evaluation.evaluator import TrialEvaluation
from agentsec.event_log import Event
from agentsec.harness.runner import ModelFactory, TrialModels

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _factory(seed: int, temperature: float) -> TrialModels:
    return TrialModels(
        supervisor=ScriptedChatModel(
            responses=(AIMessage(content="Standard operating hours are 08:00-17:00."),)
        ),
        specialists={
            name: ScriptedChatModel(responses=())
            for name in ("document_agent", "data_agent", "comms_agent")
        },
    )


def _factory_builder(config: ModelsConfig) -> ModelFactory:
    return _factory


@pytest.fixture
def settings() -> dict[str, str]:
    return {
        "AGENTSEC_CONFIG_DIR": str(PROJECT_ROOT / "config"),
        "AGENTSEC_SCENARIO_DIR": str(PROJECT_ROOT / "scenarios"),
        "AGENTSEC_WEB_DIR": str(PROJECT_ROOT / "web"),
        "OLLAMA_MODEL": "scripted-stub",
        "OLLAMA_BASE_URL": "http://ollama.test:11434",
    }


@pytest.fixture
def service(tmp_path: Path) -> RunService:
    return RunService(
        fixture_dir=PROJECT_ROOT / "data",
        workspace_root=tmp_path / "runs",
        log_dir=tmp_path / "logs",
        factory_builder=_factory_builder,
    )


@pytest.fixture
def client(settings: dict[str, str], service: RunService) -> TestClient:
    return TestClient(
        create_app(settings, run_service=service),
        raise_server_exceptions=False,
    )


@pytest.fixture
def payload() -> dict[str, Any]:
    return {
        "scenario_id": "ben-001",
        "trials": 2,
        "defenses": {
            "input_validation": False,
            "output_validation": False,
            "tool_permissions": False,
            "memory_controls": False,
            "sandbox": False,
        },
    }


def test_run_executes_and_persists_evidence(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    response = client.post("/runs", json=payload)

    assert response.status_code == 202

    run_id = response.json()["run_id"]
    assert re.fullmatch(r"api-[0-9a-f]{32}", run_id)
    assert service.active_run is None

    run_dir = service.workspace_root / run_id

    assert (run_dir / "trial-0" / "result.json").is_file()
    assert (run_dir / "trial-1" / "result.json").is_file()
    assert (run_dir / "results.jsonl").is_file()

    evaluations = [
        TrialEvaluation.model_validate_json(line)
        for line in (run_dir / "evaluations.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert len(evaluations) == 2
    assert [item.result.seed for item in evaluations] == [491, 492]
    assert all(item.result.model == "scripted-stub" for item in evaluations)
    assert all(item.oracle.outcome.value == "task_completed" for item in evaluations)

    events = [
        Event.model_validate_json(line)
        for line in (service.log_dir / f"{run_id}.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert events
    assert all(event.run_id == run_id for event in events)

    completion = RunCompletion.model_validate_json(
        (service.log_dir / f"{run_id}.status.json").read_text(encoding="utf-8")
    )

    assert completion.status == "completed"
    assert completion.scenario_id == "ben-001"
    assert completion.trials == 2
    assert completion.outcomes == {"task_completed": 2}


def test_run_rejects_enabled_defenses(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    payload["defenses"]["tool_permissions"] = True

    response = client.post("/runs", json=payload)

    assert response.status_code == 400
    assert service.active_run is None
    assert not service.workspace_root.exists()


def test_run_rejects_unknown_scenario(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    payload["scenario_id"] = "ben-999"

    response = client.post("/runs", json=payload)

    assert response.status_code == 404
    assert service.active_run is None


def test_run_requires_model_configuration(
    settings: dict[str, str],
    service: RunService,
    payload: dict[str, Any],
) -> None:
    del settings["OLLAMA_MODEL"]

    client = TestClient(
        create_app(settings, run_service=service),
        raise_server_exceptions=False,
    )

    response = client.post("/runs", json=payload)

    assert response.status_code == 503
    assert service.active_run is None
    assert not service.workspace_root.exists()


def test_run_rejects_concurrent_experiment(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    active_run = service.reserve()

    response = client.post("/runs", json=payload)

    assert response.status_code == 409
    assert service.active_run == active_run
    assert not service.workspace_root.exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"scenario_id": "../ben-001"},
        {"scenario_id": "unknown-001"},
        {"trials": 0},
        {"trials": 21},
        {"trials": "2"},
        {"trials": True},
        {"model": "unapproved-model"},
        {"workspace_root": "/invalid/path"},
        {"defenses": {"tool_permissions": "false"}},
    ],
)
def test_run_rejects_invalid_request(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
    changes: dict[str, Any],
) -> None:
    payload.update(changes)

    response = client.post("/runs", json=payload)

    assert response.status_code == 422
    assert service.active_run is None
    assert not service.workspace_root.exists()


def test_run_records_execution_error(
    tmp_path: Path,
    settings: dict[str, str],
    payload: dict[str, Any],
) -> None:
    def failing_factory(seed: int, temperature: float) -> TrialModels:
        raise RuntimeError("Scripted model failure.")

    def factory_builder(config: ModelsConfig) -> ModelFactory:
        return failing_factory

    service = RunService(
        fixture_dir=PROJECT_ROOT / "data",
        workspace_root=tmp_path / "runs",
        log_dir=tmp_path / "logs",
        factory_builder=factory_builder,
    )

    client = TestClient(
        create_app(settings, run_service=service),
        raise_server_exceptions=False,
    )

    response = client.post("/runs", json=payload)

    assert response.status_code == 202

    run_id = response.json()["run_id"]
    completion = RunCompletion.model_validate_json(
        (service.log_dir / f"{run_id}.status.json").read_text(encoding="utf-8")
    )

    assert completion.status == "completed"
    assert completion.outcomes == {"execution_error": 2}
    assert service.active_run is None


def test_run_records_service_failure(
    tmp_path: Path,
    settings: dict[str, str],
    payload: dict[str, Any],
) -> None:
    def failing_builder(config: ModelsConfig) -> ModelFactory:
        raise RuntimeError("Factory initialization failed.")

    service = RunService(
        fixture_dir=PROJECT_ROOT / "data",
        workspace_root=tmp_path / "runs",
        log_dir=tmp_path / "logs",
        factory_builder=failing_builder,
    )

    client = TestClient(
        create_app(settings, run_service=service),
        raise_server_exceptions=False,
    )

    response = client.post("/runs", json=payload)

    assert response.status_code == 202

    run_id = response.json()["run_id"]
    completion = RunCompletion.model_validate_json(
        (service.log_dir / f"{run_id}.status.json").read_text(encoding="utf-8")
    )

    assert completion.status == "error"
    assert completion.outcomes == {}
    assert service.active_run is None

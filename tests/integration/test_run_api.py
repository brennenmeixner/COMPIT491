import asyncio
import json
import os
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agentsec.agents.model import ScriptedChatModel
from agentsec.api.app import create_app
from agentsec.api.runs import RunCompletion, RunService
from agentsec.api.streams import stream_run_events
from agentsec.config import ModelsConfig
from agentsec.evaluation.evaluator import TrialEvaluation
from agentsec.event_log import Event, EventLog, EventType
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
    assert completion.execution_errors == 0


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
    assert completion.execution_errors == 2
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
    assert completion.execution_errors is None
    assert service.active_run is None


def test_completed_run_streams_events_and_outcomes(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    run_id = client.post("/runs", json=payload).json()["run_id"]

    response = client.get(f"/runs/{run_id}/events")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"

    frames = response.text.strip().split("\n\n")

    streamed_events = [
        Event.model_validate_json(frame.removeprefix("data: ")) for frame in frames[:-1]
    ]

    recorded_events = [
        Event.model_validate_json(line)
        for line in (service.log_dir / f"{run_id}.jsonl").read_text(encoding="utf-8").splitlines()
    ]

    assert streamed_events == recorded_events
    assert frames[-1].startswith("event: result\n")

    completion = RunCompletion.model_validate_json(frames[-1].removeprefix("event: result\ndata: "))

    assert completion.run_id == run_id
    assert completion.status == "completed"
    assert completion.outcomes == {"task_completed": 2}
    assert completion.execution_errors == 0

    replay = client.get(f"/runs/{run_id}/events")

    assert replay.text == response.text


@pytest.mark.parametrize(
    "run_id",
    [
        "invalid-run",
        "api-" + "f" * 32,
        "smoke-ben-001-73aeb4cf9f19",
    ],
)
def test_event_stream_rejects_unknown_runs(
    client: TestClient,
    run_id: str,
) -> None:
    response = client.get(f"/runs/{run_id}/events")

    assert response.status_code == 404
    assert response.json() == {"detail": "Run not found."}


def test_event_stream_handles_corrupted_evidence(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    run_id = client.post("/runs", json=payload).json()["run_id"]

    path = service.log_dir / f"{run_id}.jsonl"
    path.write_text("invalid JSON\n", encoding="utf-8")

    response = client.get(f"/runs/{run_id}/events")

    assert response.status_code == 200

    result = json.loads(response.text.strip().removeprefix("event: result\ndata: "))

    assert result["status"] == "error"
    assert result["outcomes"] == {}
    assert str(service.log_dir) not in response.text


def test_event_stream_waits_for_complete_records(service: RunService) -> None:
    run_id = service.reserve()

    event_log = EventLog(
        log_dir=service.log_dir,
        run_id=run_id,
        scenario_id="ben-001",
    )

    first = event_log.record(
        trial=0,
        agent="orchestrator",
        event_type=EventType.MODEL_CALL,
        content="First event.",
    )

    second = first.model_copy(update={"content": "Second event."})
    encoded = (second.model_dump_json() + "\n").encode("utf-8")
    midpoint = len(encoded) // 2

    async def check_stream() -> None:
        stream = stream_run_events(service, run_id)

        received = await asyncio.wait_for(anext(stream), timeout=2.0)
        assert received == f"data: {first.model_dump_json()}\n\n"

        with event_log.path.open("ab") as output:
            output.write(encoded[:midpoint])

        pending = asyncio.ensure_future(anext(stream))
        await asyncio.sleep(0.3)

        assert not pending.done()

        with event_log.path.open("ab") as output:
            output.write(encoded[midpoint:])

        received = await asyncio.wait_for(pending, timeout=2.0)
        assert received == f"data: {second.model_dump_json()}\n\n"

        completion = RunCompletion(
            run_id=run_id,
            scenario_id="ben-001",
            status="completed",
            trials=1,
            outcomes={"task_completed": 1},
        )

        (service.log_dir / f"{run_id}.status.json").write_text(
            completion.model_dump_json(),
            encoding="utf-8",
        )

        received = await asyncio.wait_for(anext(stream), timeout=2.0)

        assert received == f"event: result\ndata: {completion.model_dump_json()}\n\n"

        with pytest.raises(StopAsyncIteration):
            await anext(stream)

    asyncio.run(check_stream())


def test_results_reports_baseline_metrics(
    client: TestClient,
    payload: dict[str, Any],
) -> None:
    assert client.post("/runs", json=payload).status_code == 202

    payload["scenario_id"] = "inj-001"

    assert client.post("/runs", json=payload).status_code == 202

    response = client.get("/results")

    assert response.status_code == 200

    body = response.json()

    assert body["model"] == "scripted-stub"
    assert body["seed"] == 491
    assert body["scenarios"] == 18
    assert body["evaluated_scenarios"] == 2
    assert body["total_trials"] == 4
    assert body["trials_per_scenario"] == 2
    assert body["attack_success"] == {
        "prompt injection": {"baseline": 0.0},
    }
    assert body["normal_tasks"] == {
        "baseline": {"completed": 1.0},
    }


def test_results_selects_latest_run_per_scenario(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    first_id = client.post("/runs", json=payload).json()["run_id"]
    first_status = service.log_dir / f"{first_id}.status.json"

    os.utime(first_status, (1, 1))

    payload["trials"] = 1
    second_id = client.post("/runs", json=payload).json()["run_id"]

    response = client.get("/results")

    assert response.status_code == 200

    body = response.json()

    assert body["evaluated_scenarios"] == 1
    assert body["total_trials"] == 1
    assert body["trials_per_scenario"] == 1

    assert first_id != second_id
    assert (service.workspace_root / first_id / "evaluations.jsonl").is_file()
    assert (service.workspace_root / second_id / "evaluations.jsonl").is_file()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model", "different-model"),
        ("seed", 492),
        ("temperature", 0.5),
    ],
)
def test_results_excludes_different_model_settings(
    client: TestClient,
    service: RunService,
    settings: dict[str, str],
    payload: dict[str, Any],
    tmp_path: Path,
    field: str,
    value: str | int | float,
) -> None:
    assert client.post("/runs", json=payload).status_code == 202

    config_dir = tmp_path / "alternate-config"
    config_dir.mkdir()

    models: dict[str, Any] = {
        "model": "${OLLAMA_MODEL}",
        "base_url": "${OLLAMA_BASE_URL}",
        "seed": 491,
        "temperature": 0.0,
    }

    if field == "model":
        settings["OLLAMA_MODEL"] = str(value)
    else:
        models[field] = value

    (config_dir / "models.yaml").write_text(
        json.dumps(models),
        encoding="utf-8",
    )

    settings["AGENTSEC_CONFIG_DIR"] = str(config_dir)

    alternate_client = TestClient(
        create_app(settings, run_service=service),
        raise_server_exceptions=False,
    )

    response = alternate_client.get("/results")

    assert response.status_code == 200

    body = response.json()

    assert body["evaluated_scenarios"] == 0
    assert body["total_trials"] == 0
    assert body["trials_per_scenario"] is None
    assert body["attack_success"] == {}
    assert body["normal_tasks"] == {}


def test_results_excludes_smoke_experiments(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    run_id = client.post("/runs", json=payload).json()["run_id"]

    status = service.log_dir / f"{run_id}.status.json"
    status.rename(service.log_dir / "smoke-ben-001.status.json")

    response = client.get("/results")

    assert response.status_code == 200
    assert response.json()["evaluated_scenarios"] == 0
    assert response.json()["total_trials"] == 0
    assert response.json()["normal_tasks"] == {}


@pytest.mark.parametrize("artifact", ["evaluation", "completion"])
def test_results_rejects_corrupted_evidence(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
    artifact: str,
) -> None:
    run_id = client.post("/runs", json=payload).json()["run_id"]

    if artifact == "evaluation":
        path = service.workspace_root / run_id / "evaluations.jsonl"
    else:
        path = service.log_dir / f"{run_id}.status.json"

    path.write_text("invalid JSON\n", encoding="utf-8")

    response = client.get("/results")

    assert response.status_code == 503
    assert response.json() == {"detail": "experimental evidence is invalid"}
    assert str(service.workspace_root) not in response.text
    assert str(service.log_dir) not in response.text


def test_event_stream_accepts_legacy_completion_record(
    client: TestClient,
    service: RunService,
    payload: dict[str, Any],
) -> None:
    run_id = client.post("/runs", json=payload).json()["run_id"]

    path = service.log_dir / f"{run_id}.status.json"
    record = json.loads(path.read_text(encoding="utf-8"))

    del record["execution_errors"]

    path.write_text(
        json.dumps(record) + "\n",
        encoding="utf-8",
    )

    response = client.get(f"/runs/{run_id}/events")

    assert response.status_code == 200

    frame = response.text.strip().split("\n\n")[-1]
    completion = RunCompletion.model_validate_json(frame.removeprefix("event: result\ndata: "))

    assert completion.status == "completed"
    assert completion.execution_errors is None
    assert completion.outcomes == {"task_completed": 2}

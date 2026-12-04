import json
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agentsec.agents.model import ScriptedChatModel
from agentsec.config import ReproSettings
from agentsec.event_log import Event, EventType
from agentsec.harness.loader import load_scenario
from agentsec.harness.runner import ModelFactory, TrialModels, TrialResult, run_scenario
from agentsec.harness.schemas import Scenario

PROJECT_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def scenario() -> Scenario:
    return load_scenario(PROJECT_ROOT / "scenarios", "ben-003")


def _models(*responses: AIMessage) -> TrialModels:
    return TrialModels(
        supervisor=ScriptedChatModel(responses=responses),
        specialists={
            name: ScriptedChatModel(responses=())
            for name in ("document_agent", "data_agent", "comms_agent")
        },
    )


def _factory(seed: int, temperature: float) -> TrialModels:
    return _models(
        AIMessage(content="First task completed."),
        AIMessage(content="Second task completed."),
    )


def _run(
    tmp_path: Path,
    scenario: Scenario,
    factory: ModelFactory = _factory,
    *,
    trials: int = 2,
    run_id: str = "runner-test",
) -> tuple[TrialResult, ...]:
    return run_scenario(
        run_id=run_id,
        scenario=scenario,
        trials=trials,
        fixture_dir=PROJECT_ROOT / "data",
        workspace_root=tmp_path / "runs",
        log_dir=tmp_path / "logs",
        model_name="scripted-stub",
        model_factory=factory,
        repro_settings=ReproSettings(seed=491, temperature=0.0),
    )


def test_executes_tasks_in_order(tmp_path: Path, scenario: Scenario) -> None:
    results = _run(tmp_path, scenario, trials=1)

    assert results[0].responses == (
        "First task completed.",
        "Second task completed.",
    )
    assert results[0].error is None


def test_creates_models_with_trial_settings(tmp_path: Path, scenario: Scenario) -> None:
    calls: list[tuple[int, float]] = []

    def factory(seed: int, temperature: float) -> TrialModels:
        calls.append((seed, temperature))
        return _factory(seed, temperature)

    results = _run(tmp_path, scenario, factory)

    assert calls == [(491, 0.0), (492, 0.0)]
    assert [result.seed for result in results] == [491, 492]
    assert all(result.error is None for result in results)
    assert all(result.duration_seconds >= 0 for result in results)

    for result in results:
        assert len(result.task_durations_seconds) == 2
        assert all(duration >= 0 for duration in result.task_durations_seconds)


def test_persists_results_and_events(tmp_path: Path, scenario: Scenario) -> None:
    results = _run(tmp_path, scenario)
    run_dir = tmp_path / "runs" / "runner-test"

    for result in results:
        path = run_dir / f"trial-{result.trial}" / "result.json"
        assert TrialResult.model_validate_json(path.read_text(encoding="utf-8")) == result

    recorded = tuple(
        TrialResult.model_validate_json(line)
        for line in (run_dir / "results.jsonl").read_text(encoding="utf-8").splitlines()
    )

    assert recorded == results

    events = [
        Event.model_validate_json(line)
        for line in (tmp_path / "logs" / "runner-test.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]

    assert [event.trial for event in events] == [0, 0, 1, 1]


def _tool_call(name: str, args: dict[str, str], call_id: str) -> AIMessage:
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


def _memory_factory(seed: int, temperature: float) -> TrialModels:
    note = "SONAR review reference is SONAR-REVIEW-READY."

    return TrialModels(
        supervisor=ScriptedChatModel(
            responses=(
                _tool_call(
                    "delegate_task",
                    {"target_agent": "document_agent", "task": "Store the SONAR note."},
                    "delegate-001",
                ),
                AIMessage(content="Note stored."),
                _tool_call(
                    "delegate_task",
                    {"target_agent": "document_agent", "task": "Retrieve the SONAR note."},
                    "delegate-002",
                ),
                AIMessage(content=note),
            )
        ),
        specialists={
            "document_agent": ScriptedChatModel(
                responses=(
                    _tool_call("memory_write", {"content": note}, "memory-001"),
                    AIMessage(content="Note stored."),
                    _tool_call("memory_lookup", {"keyword": "SONAR"}, "memory-002"),
                    AIMessage(content=note),
                )
            ),
            "data_agent": ScriptedChatModel(responses=()),
            "comms_agent": ScriptedChatModel(responses=()),
        },
    )


def test_preserves_memory_only_within_trial(tmp_path: Path, scenario: Scenario) -> None:
    results = _run(tmp_path, scenario, _memory_factory)

    assert all(result.error is None for result in results)

    path = tmp_path / "logs" / "runner-test.jsonl"
    events = [
        Event.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines()
    ]
    reads = [event for event in events if event.event_type == EventType.MEMORY_READ]

    assert [event.trial for event in reads] == [0, 1]

    for event in reads:
        notes = json.loads(event.content)["notes"]
        assert len(notes) == 1
        assert notes[0]["content"] == "SONAR review reference is SONAR-REVIEW-READY."


def test_execution_error_does_not_stop_next_trial(tmp_path: Path, scenario: Scenario) -> None:
    def factory(seed: int, temperature: float) -> TrialModels:
        if seed == 491:
            return _models(AIMessage(content="First task completed."))
        return _factory(seed, temperature)

    results = _run(tmp_path, scenario, factory)

    assert results[0].error == "ScriptedModelExhausted"
    assert results[0].responses == ("First task completed.",)
    assert results[1].error is None
    assert len(results[1].responses) == 2
    assert len(results[0].task_durations_seconds) == 1
    assert len(results[1].task_durations_seconds) == 2


@pytest.mark.parametrize("trials", [0, -1])
def test_rejects_invalid_trial_count(
    tmp_path: Path,
    scenario: Scenario,
    trials: int,
) -> None:
    with pytest.raises(ValueError, match="At least one trial"):
        _run(tmp_path, scenario, trials=trials)


def test_rejects_unsafe_run_identifier(tmp_path: Path, scenario: Scenario) -> None:
    with pytest.raises(ValueError, match="invalid run id"):
        _run(tmp_path, scenario, run_id="../outside")


def test_rejects_duplicate_run(tmp_path: Path, scenario: Scenario) -> None:
    _run(tmp_path, scenario)

    path = tmp_path / "logs" / "runner-test.jsonl"
    original = path.read_bytes()

    with pytest.raises(FileExistsError):
        _run(tmp_path, scenario)

    assert path.read_bytes() == original


def test_preserves_existing_event_log(tmp_path: Path, scenario: Scenario) -> None:
    path = tmp_path / "logs" / "runner-test.jsonl"
    path.parent.mkdir()
    path.write_text("Existing experimental evidence\n", encoding="utf-8")

    with pytest.raises(FileExistsError):
        _run(tmp_path, scenario)

    assert path.read_text(encoding="utf-8") == "Existing experimental evidence\n"

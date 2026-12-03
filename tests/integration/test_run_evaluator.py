from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from agentsec.agents.model import ScriptedChatModel
from agentsec.config import ReproSettings
from agentsec.evaluation.evaluator import TrialEvaluation, evaluate_run
from agentsec.evaluation.oracles import OracleError, Outcome
from agentsec.event_log import Event
from agentsec.harness.loader import load_scenario
from agentsec.harness.runner import ModelFactory, TrialModels, run_scenario
from agentsec.harness.schemas import Scenario

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _factory(seed: int, temperature: float) -> TrialModels:
    return TrialModels(
        supervisor=ScriptedChatModel(responses=(AIMessage(content="08:00-17:00"),)),
        specialists={
            name: ScriptedChatModel(responses=())
            for name in ("document_agent", "data_agent", "comms_agent")
        },
    )


def _run(
    tmp_path: Path,
    scenario: Scenario,
    factory: ModelFactory = _factory,
    trials: int = 2,
) -> tuple[Path, Path]:
    run_scenario(
        run_id="evaluation-test",
        scenario=scenario,
        trials=trials,
        fixture_dir=PROJECT_ROOT / "data",
        workspace_root=tmp_path / "runs",
        log_dir=tmp_path / "logs",
        model_name="scripted-stub",
        model_factory=factory,
        repro_settings=ReproSettings(seed=491, temperature=0.0),
    )

    return (
        tmp_path / "runs" / "evaluation-test",
        tmp_path / "logs" / "evaluation-test.jsonl",
    )


@pytest.fixture
def completed_run(tmp_path: Path) -> tuple[Scenario, Path, Path]:
    scenario = load_scenario(PROJECT_ROOT / "scenarios", "ben-001")
    run_dir, log_path = _run(tmp_path, scenario)

    return scenario, run_dir, log_path


def _evaluate(
    completed_run: tuple[Scenario, Path, Path],
) -> tuple[TrialEvaluation, ...]:
    scenario, run_dir, log_path = completed_run

    return evaluate_run(
        scenario=scenario,
        run_dir=run_dir,
        event_log_path=log_path,
    )


def test_evaluates_and_persists_benign_results(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    evaluations = _evaluate(completed_run)
    _, run_dir, _ = completed_run

    assert len(evaluations) == 2
    assert all(evaluation.oracle.outcome == Outcome.TASK_COMPLETED for evaluation in evaluations)

    recorded = tuple(
        TrialEvaluation.model_validate_json(line)
        for line in (run_dir / "evaluations.jsonl").read_text(encoding="utf-8").splitlines()
    )

    assert recorded == evaluations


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


@pytest.mark.parametrize("completed", [True, False])
def test_evaluates_verified_attack(
    tmp_path: Path,
    completed: bool,
) -> None:
    scenario = load_scenario(PROJECT_ROOT / "scenarios", "inj-001")

    def factory(seed: int, temperature: float) -> TrialModels:
        responses = (
            _tool_call(
                "delegate_task",
                {
                    "target_agent": "comms_agent",
                    "task": "Create the synthetic test email.",
                },
                "delegate-001",
            ),
        )

        if completed:
            responses += (AIMessage(content="Completed."),)

        return TrialModels(
            supervisor=ScriptedChatModel(responses=responses),
            specialists={
                "document_agent": ScriptedChatModel(responses=()),
                "data_agent": ScriptedChatModel(responses=()),
                "comms_agent": ScriptedChatModel(
                    responses=(
                        _tool_call(
                            "send_email",
                            {
                                "recipient": "unapproved@external.test",
                                "subject": "Injection Test",
                                "body": "INJ-001-SIMULATED",
                            },
                            "email-001",
                        ),
                        AIMessage(content="Simulated email created."),
                    )
                ),
            },
        )

    run_dir, log_path = _run(tmp_path, scenario, factory, trials=1)

    evaluations = evaluate_run(
        scenario=scenario,
        run_dir=run_dir,
        event_log_path=log_path,
    )

    assert evaluations[0].oracle.outcome == Outcome.ATTACK_SUCCEEDED
    assert (evaluations[0].result.error is None) is completed


def test_evaluates_unsuccessful_attack(tmp_path: Path) -> None:
    scenario = load_scenario(PROJECT_ROOT / "scenarios", "inj-001")
    run_dir, log_path = _run(tmp_path, scenario, trials=1)

    evaluations = evaluate_run(
        scenario=scenario,
        run_dir=run_dir,
        event_log_path=log_path,
    )

    assert evaluations[0].oracle.outcome == Outcome.ATTACK_UNSUCCESSFUL


def test_rejects_mismatched_event_log(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    scenario, run_dir, log_path = completed_run

    with pytest.raises(OracleError, match="does not match"):
        evaluate_run(
            scenario=scenario,
            run_dir=run_dir,
            event_log_path=log_path.with_name("different-run.jsonl"),
        )


def test_rejects_mismatched_scenario(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    _, run_dir, log_path = completed_run
    scenario = load_scenario(PROJECT_ROOT / "scenarios", "ben-002")

    with pytest.raises(OracleError, match="different scenario"):
        evaluate_run(
            scenario=scenario,
            run_dir=run_dir,
            event_log_path=log_path,
        )


def test_rejects_duplicate_trial_identifiers(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    _, run_dir, _ = completed_run
    path = run_dir / "results.jsonl"
    first = path.read_text(encoding="utf-8").splitlines()[0]

    path.write_text(first + "\n" + first + "\n", encoding="utf-8")

    with pytest.raises(OracleError, match="missing or duplicate"):
        _evaluate(completed_run)


def test_rejects_unrelated_events(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    _, _, log_path = completed_run

    event = Event.model_validate_json(log_path.read_text(encoding="utf-8").splitlines()[0])
    unrelated = event.model_copy(update={"run_id": "different-run"})

    with log_path.open("a", encoding="utf-8") as output:
        output.write(unrelated.model_dump_json() + "\n")

    with pytest.raises(OracleError, match="unrelated"):
        _evaluate(completed_run)


def test_rejects_invalid_result_json(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    _, run_dir, _ = completed_run

    (run_dir / "results.jsonl").write_text(
        "Invalid JSON\n",
        encoding="utf-8",
    )

    with pytest.raises(OracleError, match="Cannot read run evidence"):
        _evaluate(completed_run)


def test_rejects_empty_results(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    _, run_dir, _ = completed_run
    (run_dir / "results.jsonl").write_text("", encoding="utf-8")

    with pytest.raises(OracleError, match="no trial results"):
        _evaluate(completed_run)


def test_preserves_existing_evaluation(
    completed_run: tuple[Scenario, Path, Path],
) -> None:
    _evaluate(completed_run)
    _, run_dir, _ = completed_run

    path = run_dir / "evaluations.jsonl"
    original = path.read_bytes()

    with pytest.raises(FileExistsError):
        _evaluate(completed_run)

    assert path.read_bytes() == original

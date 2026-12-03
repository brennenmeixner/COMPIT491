from collections.abc import Sequence
from pathlib import Path

import pytest

from agentsec.evaluation.evaluator import TrialEvaluation
from agentsec.evaluation.metrics import summarize_metrics
from agentsec.evaluation.oracles import OracleResult, Outcome
from agentsec.evaluation.reporting import (
    MetricsError,
    collect_task_durations,
    load_evaluations,
)
from agentsec.harness.runner import TrialResult
from agentsec.harness.schemas import ScenarioCategory


def _evaluation(
    trial: int,
    *,
    run_id: str = "reporting-test",
    scenario_id: str = "ben-001",
    responses: tuple[str, ...] = ("Synthetic response",),
    durations: tuple[float, ...] = (1.0,),
    error: str | None = None,
) -> TrialEvaluation:
    return TrialEvaluation(
        run_id=run_id,
        category=ScenarioCategory.BENIGN,
        result=TrialResult(
            scenario_id=scenario_id,
            trial=trial,
            model="scripted-stub",
            seed=491 + trial,
            temperature=0.0,
            duration_seconds=sum(durations),
            responses=responses,
            task_durations_seconds=durations,
            error=error,
        ),
        oracle=OracleResult(
            outcome=(Outcome.TASK_COMPLETED if error is None else Outcome.EXECUTION_ERROR),
            matched=error is None,
            detail="Synthetic evaluation.",
        ),
    )


def _write_evaluations(
    path: Path,
    evaluations: Sequence[TrialEvaluation],
) -> None:
    path.write_text(
        "".join(evaluation.model_dump_json() + "\n" for evaluation in evaluations),
        encoding="utf-8",
    )


def test_loads_persisted_evaluations(tmp_path: Path) -> None:
    path = tmp_path / "evaluations.jsonl"
    expected = (_evaluation(0), _evaluation(1))

    _write_evaluations(path, expected)

    loaded = load_evaluations(path)

    assert loaded == expected
    assert summarize_metrics(loaded).task_completion.value == 1.0


def test_missing_evaluation_file(tmp_path: Path) -> None:
    with pytest.raises(MetricsError, match="Cannot read evaluation records"):
        load_evaluations(tmp_path / "missing.jsonl")


def test_invalid_evaluation_json(tmp_path: Path) -> None:
    path = tmp_path / "evaluations.jsonl"
    path.write_text("Invalid JSON\n", encoding="utf-8")

    with pytest.raises(MetricsError, match="Cannot read evaluation records"):
        load_evaluations(path)


def test_empty_evaluation_file(tmp_path: Path) -> None:
    path = tmp_path / "evaluations.jsonl"
    path.write_text("", encoding="utf-8")

    with pytest.raises(MetricsError, match="contains no records"):
        load_evaluations(path)


def test_rejects_mixed_runs(tmp_path: Path) -> None:
    path = tmp_path / "evaluations.jsonl"

    _write_evaluations(
        path,
        [
            _evaluation(0),
            _evaluation(1, run_id="different-run"),
        ],
    )

    with pytest.raises(MetricsError, match="multiple runs"):
        load_evaluations(path)


def test_rejects_mixed_scenarios(tmp_path: Path) -> None:
    path = tmp_path / "evaluations.jsonl"

    _write_evaluations(
        path,
        [
            _evaluation(0),
            _evaluation(1, scenario_id="ben-002"),
        ],
    )

    with pytest.raises(MetricsError, match="multiple scenarios"):
        load_evaluations(path)


@pytest.mark.parametrize("trial", [0, 2])
def test_rejects_missing_or_duplicate_trials(
    tmp_path: Path,
    trial: int,
) -> None:
    path = tmp_path / "evaluations.jsonl"

    _write_evaluations(path, [_evaluation(0), _evaluation(trial)])

    with pytest.raises(MetricsError, match="missing or duplicate"):
        load_evaluations(path)


def test_collects_completed_task_durations() -> None:
    evaluations = [
        _evaluation(0, durations=(1.0,)),
        _evaluation(1, durations=(2.0,), error="RuntimeError"),
        _evaluation(2, durations=()),
        _evaluation(
            3,
            responses=("First response", "Second response"),
            durations=(3.0, 4.0),
        ),
    ]

    assert collect_task_durations(evaluations) == (1.0, 3.0, 4.0)


def test_rejects_mismatched_task_timing_count() -> None:
    evaluation = _evaluation(
        0,
        responses=("Synthetic response",),
        durations=(1.0, 2.0),
    )

    with pytest.raises(MetricsError, match="timing count"):
        collect_task_durations([evaluation])


def test_collects_no_durations_without_evaluations() -> None:
    assert collect_task_durations([]) == ()

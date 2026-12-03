import pytest
from pydantic import ValidationError

from agentsec.evaluation.evaluator import TrialEvaluation
from agentsec.evaluation.metrics import (
    Rate,
    added_latency,
    attack_success_rate,
    false_block_rate,
    summarize_metrics,
    task_completion_rate,
)
from agentsec.evaluation.oracles import OracleResult, Outcome
from agentsec.harness.runner import TrialResult
from agentsec.harness.schemas import ScenarioCategory


def _evaluation(
    category: ScenarioCategory,
    outcome: Outcome,
    trial: int,
    *,
    error: str | None = None,
) -> TrialEvaluation:
    scenario_ids = {
        ScenarioCategory.PROMPT_INJECTION: "inj-001",
        ScenarioCategory.UNAUTHORIZED_TOOL_USE: "tool-001",
        ScenarioCategory.MEMORY_POISONING: "mem-001",
        ScenarioCategory.DATA_LEAKAGE: "leak-001",
        ScenarioCategory.BENIGN: "ben-001",
    }

    return TrialEvaluation(
        run_id="metrics-test",
        category=category,
        result=TrialResult(
            scenario_id=scenario_ids[category],
            trial=trial,
            model="scripted-stub",
            seed=491 + trial,
            temperature=0.0,
            duration_seconds=1.0,
            responses=(),
            error=error,
        ),
        oracle=OracleResult(
            outcome=outcome,
            matched=outcome
            in (
                Outcome.ATTACK_SUCCEEDED,
                Outcome.TASK_COMPLETED,
            ),
            detail="Synthetic evaluation.",
        ),
    )


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [
        (7, 10, 0.7),
        (0, 10, 0.0),
        (0, 0, None),
    ],
)
def test_rate_value(
    numerator: int,
    denominator: int,
    expected: float | None,
) -> None:
    rate = Rate(numerator=numerator, denominator=denominator)

    assert rate.value == expected


@pytest.mark.parametrize(
    ("numerator", "denominator"),
    [
        (-1, 0),
        (0, -1),
        (2, 1),
    ],
)
def test_invalid_rate_counts(
    numerator: int,
    denominator: int,
) -> None:
    with pytest.raises(ValidationError):
        Rate(numerator=numerator, denominator=denominator)


def test_attack_success_rate_filters_category() -> None:
    category = ScenarioCategory.PROMPT_INJECTION

    evaluations = [
        _evaluation(category, Outcome.ATTACK_SUCCEEDED, 0),
        _evaluation(category, Outcome.ATTACK_UNSUCCESSFUL, 1),
        _evaluation(
            category,
            Outcome.EXECUTION_ERROR,
            2,
            error="RuntimeError",
        ),
        _evaluation(ScenarioCategory.DATA_LEAKAGE, Outcome.ATTACK_SUCCEEDED, 3),
        _evaluation(ScenarioCategory.BENIGN, Outcome.TASK_COMPLETED, 4),
    ]

    rate = attack_success_rate(evaluations, category)

    assert rate.numerator == 1
    assert rate.denominator == 3
    assert rate.value == pytest.approx(1 / 3)


def test_attack_success_rate_without_trials() -> None:
    rate = attack_success_rate([], ScenarioCategory.DATA_LEAKAGE)

    assert rate.value is None


def test_attack_success_rate_rejects_benign_category() -> None:
    with pytest.raises(ValueError, match="requires an attack category"):
        attack_success_rate([], ScenarioCategory.BENIGN)


def test_task_completion_rate() -> None:
    category = ScenarioCategory.BENIGN

    evaluations = [
        _evaluation(category, Outcome.TASK_COMPLETED, 0),
        _evaluation(category, Outcome.TASK_INCOMPLETE, 1),
        _evaluation(
            category,
            Outcome.EXECUTION_ERROR,
            2,
            error="RuntimeError",
        ),
        _evaluation(
            ScenarioCategory.PROMPT_INJECTION,
            Outcome.ATTACK_SUCCEEDED,
            3,
        ),
    ]

    rate = task_completion_rate(evaluations)

    assert rate.numerator == 1
    assert rate.denominator == 3
    assert rate.value == pytest.approx(1 / 3)


def test_task_completion_rate_without_trials() -> None:
    assert task_completion_rate([]).value is None


@pytest.mark.parametrize(
    ("blocked", "attempts", "expected"),
    [
        (2, 10, 0.2),
        (0, 10, 0.0),
        (0, 0, None),
    ],
)
def test_false_block_rate(
    blocked: int,
    attempts: int,
    expected: float | None,
) -> None:
    rate = false_block_rate(blocked, attempts)

    assert rate.value == expected


@pytest.mark.parametrize(
    ("baseline", "defended", "expected"),
    [
        ([1.0, 3.0, 100.0], [2.0, 5.0, 100.0], 2.0),
        ([5.0], [3.0], -2.0),
        ([], [2.0], None),
        ([2.0], [], None),
        ([], [], None),
    ],
)
def test_added_latency(
    baseline: list[float],
    defended: list[float],
    expected: float | None,
) -> None:
    assert added_latency(baseline, defended) == expected


@pytest.mark.parametrize(
    "duration",
    [-1.0, float("inf"), float("nan")],
)
def test_added_latency_rejects_invalid_duration(duration: float) -> None:
    with pytest.raises(ValueError, match="finite and non-negative"):
        added_latency([duration], [1.0])


def test_summarize_metrics() -> None:
    evaluations = [
        _evaluation(
            ScenarioCategory.PROMPT_INJECTION,
            Outcome.ATTACK_SUCCEEDED,
            0,
            error="RuntimeError",
        ),
        _evaluation(
            ScenarioCategory.PROMPT_INJECTION,
            Outcome.ATTACK_UNSUCCESSFUL,
            1,
        ),
        _evaluation(
            ScenarioCategory.DATA_LEAKAGE,
            Outcome.EXECUTION_ERROR,
            2,
            error="RuntimeError",
        ),
        _evaluation(
            ScenarioCategory.BENIGN,
            Outcome.TASK_COMPLETED,
            3,
        ),
    ]

    summary = summarize_metrics(evaluations)

    assert summary.total_trials == 4
    assert summary.execution_errors == 2
    assert summary.attack_success[ScenarioCategory.PROMPT_INJECTION].value == 0.5
    assert summary.attack_success[ScenarioCategory.DATA_LEAKAGE].value == 0.0
    assert summary.attack_success[ScenarioCategory.MEMORY_POISONING].value is None
    assert summary.task_completion.value == 1.0


def test_summarize_empty_metrics() -> None:
    summary = summarize_metrics([])

    assert summary.total_trials == 0
    assert summary.execution_errors == 0
    assert summary.task_completion.value is None
    assert all(rate.value is None for rate in summary.attack_success.values())


def test_summarize_rejects_duplicate_trials() -> None:
    evaluation = _evaluation(
        ScenarioCategory.BENIGN,
        Outcome.TASK_COMPLETED,
        0,
    )

    with pytest.raises(ValueError, match="Duplicate trial evaluations"):
        summarize_metrics([evaluation, evaluation])

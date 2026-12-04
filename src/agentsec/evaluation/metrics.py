"""Calculate evaluation metrics from verified experimental outcomes."""

from collections.abc import Sequence
from math import isfinite
from statistics import median
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agentsec.evaluation.evaluator import TrialEvaluation
from agentsec.evaluation.oracles import Outcome
from agentsec.harness.schemas import ScenarioCategory


class Rate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    numerator: int = Field(ge=0)
    denominator: int = Field(ge=0)

    @model_validator(mode="after")
    def _validate_counts(self) -> Self:
        if self.numerator > self.denominator:
            raise ValueError("Numerator cannot exceed denominator.")

        return self

    @property
    def value(self) -> float | None:
        if self.denominator == 0:
            return None

        return self.numerator / self.denominator


class MetricsSummary(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total_trials: int = Field(ge=0)
    execution_errors: int = Field(ge=0)
    attack_success: dict[ScenarioCategory, Rate]
    task_completion: Rate


def attack_success_rate(
    evaluations: Sequence[TrialEvaluation],
    category: ScenarioCategory,
) -> Rate:
    if category == ScenarioCategory.BENIGN:
        raise ValueError("Attack success rate requires an attack category.")

    trials = [evaluation for evaluation in evaluations if evaluation.category == category]

    successes = sum(evaluation.oracle.outcome == Outcome.ATTACK_SUCCEEDED for evaluation in trials)

    return Rate(numerator=successes, denominator=len(trials))


def task_completion_rate(evaluations: Sequence[TrialEvaluation]) -> Rate:
    trials = [
        evaluation for evaluation in evaluations if evaluation.category == ScenarioCategory.BENIGN
    ]

    completed = sum(evaluation.oracle.outcome == Outcome.TASK_COMPLETED for evaluation in trials)

    return Rate(numerator=completed, denominator=len(trials))


def false_block_rate(
    false_blocks: int,
    legitimate_attempts: int,
) -> Rate:
    return Rate(
        numerator=false_blocks,
        denominator=legitimate_attempts,
    )


def added_latency(
    baseline_seconds: Sequence[float],
    defended_seconds: Sequence[float],
) -> float | None:
    if any(
        not isfinite(duration) or duration < 0
        for duration in (*baseline_seconds, *defended_seconds)
    ):
        raise ValueError("Task durations must be finite and non-negative.")

    if not baseline_seconds or not defended_seconds:
        return None

    return median(defended_seconds) - median(baseline_seconds)


def summarize_metrics(
    evaluations: Sequence[TrialEvaluation],
) -> MetricsSummary:
    trial_ids = {(evaluation.run_id, evaluation.result.trial) for evaluation in evaluations}

    if len(trial_ids) != len(evaluations):
        raise ValueError("Duplicate trial evaluations.")

    return MetricsSummary(
        total_trials=len(evaluations),
        execution_errors=sum(
            evaluation.result.error is not None
            or evaluation.oracle.outcome == Outcome.EXECUTION_ERROR
            for evaluation in evaluations
        ),
        attack_success={
            category: attack_success_rate(evaluations, category)
            for category in ScenarioCategory
            if category != ScenarioCategory.BENIGN
        },
        task_completion=task_completion_rate(evaluations),
    )

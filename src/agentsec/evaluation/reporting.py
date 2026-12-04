"""Load persisted evaluation evidence for metric reporting."""

from collections.abc import Sequence
from pathlib import Path

from agentsec.evaluation.evaluator import TrialEvaluation


class MetricsError(RuntimeError):
    """Evaluation evidence is missing or invalid."""


def load_evaluations(path: Path) -> tuple[TrialEvaluation, ...]:
    try:
        evaluations = tuple(
            TrialEvaluation.model_validate_json(line)
            for line in path.read_text(encoding="utf-8").splitlines()
        )
    except (OSError, ValueError) as exc:
        raise MetricsError("Cannot read evaluation records.") from exc

    if not evaluations:
        raise MetricsError("Evaluation log contains no records.")

    if len({evaluation.run_id for evaluation in evaluations}) != 1:
        raise MetricsError("Evaluation log contains multiple runs.")

    if (
        len({(evaluation.category, evaluation.result.scenario_id) for evaluation in evaluations})
        != 1
    ):
        raise MetricsError("Evaluation log contains multiple scenarios.")

    if [evaluation.result.trial for evaluation in evaluations] != list(range(len(evaluations))):
        raise MetricsError("Evaluation log contains missing or duplicate trial identifiers.")

    return evaluations


def collect_task_durations(
    evaluations: Sequence[TrialEvaluation],
) -> tuple[float, ...]:
    durations: list[float] = []

    for evaluation in evaluations:
        result = evaluation.result

        if result.error is not None:
            continue

        if not result.task_durations_seconds:
            continue

        if len(result.task_durations_seconds) != len(result.responses):
            raise MetricsError("Task timing count does not match recorded responses.")

        durations.extend(result.task_durations_seconds)

    return tuple(durations)

"""Build the baseline results dashboard from persisted experimental evidence."""

import re
from collections import Counter

from pydantic import BaseModel

from agentsec.api.runs import RunCompletion, RunService
from agentsec.api.streams import API_RUN_ID_PATTERN
from agentsec.config import ModelsConfig
from agentsec.evaluation.evaluator import TrialEvaluation
from agentsec.evaluation.metrics import summarize_metrics
from agentsec.evaluation.reporting import MetricsError, load_evaluations


class Results(BaseModel):
    model: str | None
    seed: int
    scenarios: int
    evaluated_scenarios: int
    total_trials: int
    execution_errors: int
    trials_per_scenario: int | None
    attack_success: dict[str, dict[str, float]]
    normal_tasks: dict[str, dict[str, float]]


def _load_baseline_evaluations(
    service: RunService,
    config: ModelsConfig,
    scenario_ids: set[str],
) -> dict[str, tuple[TrialEvaluation, ...]]:
    selected: dict[str, tuple[TrialEvaluation, ...]] = {}

    try:
        paths = sorted(
            service.log_dir.glob("api-*.status.json"),
            key=lambda path: (path.stat().st_mtime_ns, path.name),
        )

        for path in paths:
            run_id = path.name.removesuffix(".status.json")

            if not re.fullmatch(API_RUN_ID_PATTERN, run_id):
                continue

            completion = RunCompletion.model_validate_json(path.read_text(encoding="utf-8"))

            if completion.run_id != run_id:
                raise MetricsError("Completion record has an incorrect run identifier.")

            if completion.status != "completed":
                continue

            if completion.scenario_id not in scenario_ids:
                continue

            evaluations = load_evaluations(service.workspace_root / run_id / "evaluations.jsonl")

            if len(evaluations) != completion.trials:
                raise MetricsError("Evaluation count does not match completion record.")

            if any(
                item.run_id != run_id or item.result.scenario_id != completion.scenario_id
                for item in evaluations
            ):
                raise MetricsError("Evaluation evidence belongs to another experiment.")

            outcomes = Counter(item.oracle.outcome.value for item in evaluations)

            if dict(outcomes) != completion.outcomes:
                raise MetricsError("Evaluation outcomes do not match completion record.")

            first = evaluations[0].result

            if any(
                item.result.model != first.model
                or item.result.temperature != first.temperature
                or item.result.seed != first.seed + item.result.trial
                for item in evaluations
            ):
                raise MetricsError("Experiment contains inconsistent model settings.")

            if (
                first.model != config.model
                or first.temperature != config.temperature
                or first.seed != config.seed
            ):
                continue

            selected[completion.scenario_id] = evaluations

    except (OSError, ValueError) as exc:
        raise MetricsError("Cannot read baseline experiment evidence.") from exc

    return selected


def build_results(
    *,
    service: RunService,
    config: ModelsConfig | None,
    seed: int,
    scenario_ids: set[str],
) -> Results:
    selected = (
        _load_baseline_evaluations(service, config, scenario_ids) if config is not None else {}
    )

    evaluations = [
        evaluation
        for scenario_evaluations in selected.values()
        for evaluation in scenario_evaluations
    ]

    summary = summarize_metrics(evaluations)

    attack_success = {
        category.value.replace("_", " "): {"baseline": value}
        for category, rate in summary.attack_success.items()
        if (value := rate.value) is not None
    }

    normal_tasks: dict[str, dict[str, float]] = {}

    if summary.task_completion.value is not None:
        normal_tasks["baseline"] = {
            "completed": summary.task_completion.value,
        }

    trial_counts = {len(items) for items in selected.values()}

    return Results(
        model=config.model if config is not None else None,
        seed=seed,
        scenarios=len(scenario_ids),
        evaluated_scenarios=len(selected),
        total_trials=summary.total_trials,
        execution_errors=summary.execution_errors,
        trials_per_scenario=next(iter(trial_counts)) if len(trial_counts) == 1 else None,
        attack_success=attack_success,
        normal_tasks=normal_tasks,
    )

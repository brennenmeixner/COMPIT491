"""Evaluate completed experimental runs and preserve their outcomes."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from agentsec.evaluation.oracles import OracleError, OracleResult, evaluate_trial
from agentsec.event_log import RUN_ID_PATTERN, Event
from agentsec.harness.runner import TrialResult
from agentsec.harness.schemas import Scenario, ScenarioCategory


class TrialEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str = Field(pattern=RUN_ID_PATTERN)
    category: ScenarioCategory
    result: TrialResult
    oracle: OracleResult


def evaluate_run(
    *,
    scenario: Scenario,
    run_dir: Path,
    event_log_path: Path,
) -> tuple[TrialEvaluation, ...]:
    run_id = run_dir.name

    if event_log_path.stem != run_id:
        raise OracleError("Event log does not match the run identifier.")

    try:
        results = [
            TrialResult.model_validate_json(line)
            for line in (run_dir / "results.jsonl").read_text(encoding="utf-8").splitlines()
        ]

        events = [
            Event.model_validate_json(line)
            for line in event_log_path.read_text(encoding="utf-8").splitlines()
        ]

    except (OSError, ValueError) as exc:
        raise OracleError("Cannot read run evidence.") from exc

    if not results:
        raise OracleError("Run contains no trial results.")

    if any(result.scenario_id != scenario.id for result in results):
        raise OracleError("Run contains results for a different scenario.")

    if [result.trial for result in results] != list(range(len(results))):
        raise OracleError("Run contains missing or duplicate trial identifiers.")

    if any(
        event.run_id != run_id or event.scenario_id != scenario.id or event.trial >= len(results)
        for event in events
    ):
        raise OracleError("Event log contains unrelated experimental evidence.")

    evaluations = tuple(
        TrialEvaluation(
            run_id=run_id,
            category=scenario.category,
            result=result,
            oracle=evaluate_trial(
                scenario=scenario,
                result=result,
                trial_dir=run_dir / f"trial-{result.trial}",
                events=events,
            ),
        )
        for result in results
    )

    with (run_dir / "evaluations.jsonl").open("x", encoding="utf-8") as output:
        for evaluation in evaluations:
            output.write(evaluation.model_dump_json() + "\n")

    return evaluations

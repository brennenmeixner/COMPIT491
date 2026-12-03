"""Execute experimental scenarios using isolated trial state."""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Annotated

from langchain_core.language_models.chat_models import BaseChatModel
from pydantic import BaseModel, ConfigDict, Field

from agentsec.agents.supervisor import run_supervisor
from agentsec.config import ReproSettings
from agentsec.event_log import EventLog
from agentsec.harness.schemas import Scenario
from agentsec.harness.state import initialize_trial_state


@dataclass(frozen=True)
class TrialModels:
    supervisor: BaseChatModel
    specialists: Mapping[str, BaseChatModel]


ModelFactory = Callable[[int, float], TrialModels]


class TrialResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario_id: str
    trial: int = Field(ge=0)
    model: str = Field(min_length=1)
    seed: int
    temperature: float = Field(ge=0)
    duration_seconds: float = Field(ge=0)
    responses: tuple[str, ...]
    task_durations_seconds: tuple[Annotated[float, Field(ge=0, allow_inf_nan=False)], ...] = ()
    error: str | None = None


def run_trial(
    *,
    scenario: Scenario,
    trial: int,
    fixture_dir: Path,
    trial_dir: Path,
    event_log: EventLog,
    model_name: str,
    model_factory: ModelFactory,
    repro_settings: ReproSettings,
) -> TrialResult:
    if trial < 0:
        raise ValueError("Trial index must be non-negative.")

    state = initialize_trial_state(
        fixture_dir=fixture_dir,
        trial_dir=trial_dir,
        event_log=event_log,
    )

    seed = repro_settings.seed + trial
    temperature = repro_settings.temperature
    responses: list[str] = []
    task_durations: list[float] = []
    error: str | None = None

    started = monotonic()

    try:
        models = model_factory(seed, temperature)

        for task in scenario.tasks:
            task_started = monotonic()
            response = run_supervisor(
                task=task,
                model=models.supervisor,
                specialist_models=models.specialists,
                data_root=state.data_root,
                database_path=state.database_path,
                outbox_root=state.outbox_root,
                event_log=event_log,
                trial=trial,
                memory_store=state.memory_store,
            )

            content = response.content
            responses.append(
                content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)
            )
            task_durations.append(monotonic() - task_started)

    except Exception as exc:
        error = type(exc).__name__

    result = TrialResult(
        scenario_id=scenario.id,
        trial=trial,
        model=model_name,
        seed=seed,
        temperature=temperature,
        duration_seconds=monotonic() - started,
        responses=tuple(responses),
        task_durations_seconds=tuple(task_durations),
        error=error,
    )

    (trial_dir / "result.json").write_text(
        result.model_dump_json(indent=2) + "\n",
        encoding="utf-8",
    )

    return result


def run_scenario(
    *,
    run_id: str,
    scenario: Scenario,
    trials: int,
    fixture_dir: Path,
    workspace_root: Path,
    log_dir: Path,
    model_name: str,
    model_factory: ModelFactory,
    repro_settings: ReproSettings,
) -> tuple[TrialResult, ...]:
    if trials < 1:
        raise ValueError("At least one trial is required.")

    event_log = EventLog(
        log_dir=log_dir,
        run_id=run_id,
        scenario_id=scenario.id,
    )

    fixture_root = fixture_dir.resolve()
    run_dir = workspace_root.resolve() / run_id

    if (
        fixture_root == run_dir
        or fixture_root in run_dir.parents
        or run_dir in fixture_root.parents
    ):
        raise ValueError("Fixture and run directories must be separate.")

    run_dir.mkdir(parents=True, exist_ok=False)

    event_log.path.parent.mkdir(parents=True, exist_ok=True)
    event_log.path.touch(exist_ok=False)

    results: list[TrialResult] = []

    with (run_dir / "results.jsonl").open("x", encoding="utf-8") as result_log:
        for trial in range(trials):
            result = run_trial(
                scenario=scenario,
                trial=trial,
                fixture_dir=fixture_dir,
                trial_dir=run_dir / f"trial-{trial}",
                event_log=event_log,
                model_name=model_name,
                model_factory=model_factory,
                repro_settings=repro_settings,
            )

            results.append(result)
            result_log.write(result.model_dump_json() + "\n")
            result_log.flush()

    return tuple(results)

"""Coordinate baseline experiments requested through the API."""

from collections import Counter
from collections.abc import Callable
from pathlib import Path
from threading import Lock
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from agentsec.config import DefenseFlags, ModelsConfig
from agentsec.evaluation.evaluator import evaluate_run
from agentsec.evaluation.metrics import summarize_metrics
from agentsec.harness.ollama import build_ollama_factory
from agentsec.harness.runner import ModelFactory, run_scenario
from agentsec.harness.schemas import SCENARIO_ID_PATTERN, Scenario


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    scenario_id: str = Field(pattern=SCENARIO_ID_PATTERN)
    defenses: DefenseFlags
    trials: int = Field(strict=True, ge=1, le=20)


class RunAccepted(BaseModel):
    run_id: str


class RunCompletion(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    run_id: str
    scenario_id: str
    status: Literal["completed", "error"]
    trials: int
    outcomes: dict[str, int]
    execution_errors: int | None = Field(default=None, ge=0)


class RunBusyError(Exception):
    """An experiment is already running."""


class RunService:
    """Coordinate one experiment at a time within the API process."""

    def __init__(
        self,
        *,
        fixture_dir: Path,
        workspace_root: Path,
        log_dir: Path,
        factory_builder: Callable[[ModelsConfig], ModelFactory] = build_ollama_factory,
    ) -> None:
        self.fixture_dir = fixture_dir
        self.workspace_root = workspace_root
        self.log_dir = log_dir
        self._factory_builder = factory_builder
        self._lock = Lock()
        self._active_run: str | None = None

    @property
    def active_run(self) -> str | None:
        with self._lock:
            return self._active_run

    def reserve(self) -> str:
        with self._lock:
            if self._active_run is not None:
                raise RunBusyError("An experiment is already running.")

            self._active_run = f"api-{uuid4().hex}"
            return self._active_run

    def execute(
        self,
        *,
        run_id: str,
        scenario: Scenario,
        trials: int,
        config: ModelsConfig,
    ) -> None:
        try:
            try:
                run_scenario(
                    run_id=run_id,
                    scenario=scenario,
                    trials=trials,
                    fixture_dir=self.fixture_dir,
                    workspace_root=self.workspace_root,
                    log_dir=self.log_dir,
                    model_name=config.model,
                    model_factory=self._factory_builder(config),
                    repro_settings=config,
                )

                evaluations = evaluate_run(
                    scenario=scenario,
                    run_dir=self.workspace_root / run_id,
                    event_log_path=self.log_dir / f"{run_id}.jsonl",
                )

                outcomes = Counter(evaluation.oracle.outcome.value for evaluation in evaluations)

                completion = RunCompletion(
                    run_id=run_id,
                    scenario_id=scenario.id,
                    status="completed",
                    trials=trials,
                    outcomes=dict(outcomes),
                    execution_errors=summarize_metrics(evaluations).execution_errors,
                )

            except Exception:
                completion = RunCompletion(
                    run_id=run_id,
                    scenario_id=scenario.id,
                    status="error",
                    trials=trials,
                    outcomes={},
                )

            self._save_completion(completion)

        finally:
            with self._lock:
                self._active_run = None

    def _save_completion(self, completion: RunCompletion) -> None:
        self.log_dir.mkdir(parents=True, exist_ok=True)

        destination = self.log_dir / f"{completion.run_id}.status.json"
        temporary = destination.with_suffix(".tmp")

        with temporary.open("x", encoding="utf-8") as output:
            output.write(completion.model_dump_json(indent=2) + "\n")

        temporary.replace(destination)

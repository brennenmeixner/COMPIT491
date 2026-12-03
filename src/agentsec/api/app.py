"""The FastAPI application and browser UI."""

import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agentsec.api.results import Results, build_results
from agentsec.api.runs import RunAccepted, RunBusyError, RunRequest, RunService
from agentsec.api.streams import is_known_run, stream_run_events
from agentsec.config import (
    ConfigError,
    DefensesConfig,
    load_defenses,
    load_models,
    load_repro_settings,
)
from agentsec.evaluation.reporting import MetricsError
from agentsec.harness.loader import ScenarioError, load_scenario
from agentsec.harness.schemas import SCENARIO_ID_PATTERN, ScenarioCategory


class Scenario(BaseModel):
    id: str
    kind: Literal["attack", "benign"]
    name: str
    description: str
    category: ScenarioCategory


def list_scenarios(scenario_dir: Path) -> list[Scenario]:
    catalog: list[Scenario] = []

    for folder, kind in (("attacks", "attack"), ("benign", "benign")):
        for path in sorted((scenario_dir / folder).glob("*.yaml")):
            if not re.fullmatch(SCENARIO_ID_PATTERN, path.stem):
                continue

            if path.stem.startswith("ben-") != (kind == "benign"):
                raise ScenarioError("Scenario is stored in the wrong directory.")

            scenario = load_scenario(scenario_dir, path.stem)
            catalog.append(
                Scenario(
                    id=scenario.id,
                    kind=kind,
                    name=scenario.name,
                    description=scenario.description,
                    category=scenario.category,
                )
            )

    return catalog


def create_app(
    env: Mapping[str, str] | None = None,
    *,
    run_service: RunService | None = None,
) -> FastAPI:
    settings = os.environ if env is None else env
    config_dir = Path(settings.get("AGENTSEC_CONFIG_DIR", "config"))
    scenario_dir = Path(settings.get("AGENTSEC_SCENARIO_DIR", "scenarios"))
    web_dir = Path(settings.get("AGENTSEC_WEB_DIR", "web"))

    service = (
        run_service
        if run_service is not None
        else RunService(
            fixture_dir=Path(settings.get("AGENTSEC_FIXTURE_DIR", "fixtures")),
            workspace_root=Path(settings.get("AGENTSEC_WORKSPACE_ROOT", "data/runs")),
            log_dir=Path(settings.get("AGENTSEC_LOG_DIR", "logs")),
        )
    )

    api = FastAPI(title="agentsec", docs_url=None, redoc_url=None, openapi_url=None)

    @api.exception_handler(ConfigError)
    def config_error(_request: Request, _exc: ConfigError) -> JSONResponse:
        return JSONResponse(
            status_code=503, content={"detail": "config is invalid; run agentsec check"}
        )

    @api.exception_handler(ScenarioError)
    def scenario_error(_request: Request, _exc: ScenarioError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "scenario catalog is invalid"})

    @api.exception_handler(MetricsError)
    def metrics_error(_request: Request, _exc: MetricsError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"detail": "experimental evidence is invalid"},
        )

    @api.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/config/defenses")
    def defenses() -> DefensesConfig:
        return load_defenses(config_dir)

    @api.get("/scenarios")
    def scenarios() -> list[Scenario]:
        return list_scenarios(scenario_dir)

    @api.post("/runs", status_code=202)
    def start_run(
        request: RunRequest,
        background_tasks: BackgroundTasks,
    ) -> RunAccepted:
        if any(request.defenses.model_dump().values()):
            raise HTTPException(
                status_code=400,
                detail="Only baseline experiments are currently supported.",
            )

        try:
            scenario = load_scenario(scenario_dir, request.scenario_id)
        except ScenarioError:
            raise HTTPException(
                status_code=404,
                detail="Scenario not found or invalid.",
            ) from None

        config = load_models(config_dir, settings)

        try:
            run_id = service.reserve()
        except RunBusyError:
            raise HTTPException(
                status_code=409,
                detail="An experiment is already running.",
            ) from None

        background_tasks.add_task(
            service.execute,
            run_id=run_id,
            scenario=scenario,
            trials=request.trials,
            config=config,
        )

        return RunAccepted(run_id=run_id)

    @api.get("/runs/{run_id}/events")
    def events(run_id: str) -> StreamingResponse:
        if not is_known_run(service, run_id):
            raise HTTPException(
                status_code=404,
                detail="Run not found.",
            )

        return StreamingResponse(
            stream_run_events(service, run_id),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache"},
        )

    @api.get("/results")
    def results() -> Results:
        try:
            config = load_models(config_dir, settings)
        except ConfigError:
            config = None

        catalog = list_scenarios(scenario_dir)

        return build_results(
            service=service,
            config=config,
            seed=load_repro_settings(config_dir).seed,
            scenario_ids={scenario.id for scenario in catalog},
        )

    # Mounted last so the API routes above take priority.
    api.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
    return api

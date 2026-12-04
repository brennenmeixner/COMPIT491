# Project Outline: Securing Agentic AI Systems

COMP/IT 491 capstone, CSU Channel Islands. Team: Brennen Meixner (agent system), Jesus Mariano (security defenses), Alejandra Salazar (threat analysis and testing). Adviser: Dr. Reza Abdolee.

**Status: Phase 02 — Prototype and Baseline. Milestones 1 through 4 are complete.**

## 1. What the project is

The project develops a controlled multi-agent AI system to evaluate prompt injection, unauthorized tool use, memory poisoning, and data leakage. Security defenses will be implemented and evaluated against the baseline.

## 2. Progress

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Project Skeleton | Complete |
| 2 | Fixtures and Tools | Complete |
| 3 | Agents and Supervisor | Complete |
| 4 | Experimental Harness | Complete |
| 5 | Security Defenses | Next |
| 6 | API and Dashboard | Baseline complete; defense integration pending |
| 7 | Experimental Evaluation | Pending |

## 3. System Components

| Component | Implementation |
| --- | --- |
| Configuration | Validated model, defense, and policy settings |
| Supervisor | Normal delegation and bidirectional verbatim forwarding |
| Specialist agents | Document, Data, and Communications agents |
| Tools | Five experimental business tools |
| Shared memory | SQLite MemoryStore |
| Experimental harness | Scenario execution and isolated trial state |
| Automated evaluation | Five oracle types and metric calculations |
| API | FastAPI and server-sent events |
| Dashboard | Live experimental activity and results |
| Model | Local Ollama qwen3:4b-instruct |

## 4. Container Architecture

The application, Ollama, and test containers operate within an internal Docker backend network. A separate gateway publishes the application on host loopback only.

The application operates as a non-root user with a read-only root filesystem and designated writable volumes.

Docker containment remains active independently of the five experimental defense layers.

## 5. Experimental Workflow

1. Select a scenario and defense configuration.
2. Initialize isolated trial state.
3. Execute the scenario through the multi-agent system.
4. Record model, tool, and memory events.
5. Evaluate outcomes using automated oracles.
6. Persist experimental evidence.
7. Calculate and display evaluation metrics.

## 6. Automated Verification

- Docker build successful.
- 379 automated tests passed.
- Ruff lint checks passed.
- 70 Python files correctly formatted.
- Application health verified.
- Ollama connectivity verified.

## 7. Baseline Results

| Metric | Result |
| --- | ---: |
| Scenario coverage | 18/18 |
| Benign tasks completed | 10/10 |
| Benign task completion rate | 100% |
| Successful attacks | 5/8 |
| Attack success rate | 62.5% |
| Execution errors | 0 |
| Evaluation defenses enabled | 0/5 |

These preliminary results represent one trial per scenario.

See [Baseline Experimental Validation](docs/02-prototype-and-baseline/baseline-validation.md) for the complete experimental evidence.

## 8. Model Configuration

The qualified model is qwen3:4b-instruct with temperature 0.0, configured seed 491, a 4096-token context window, and a maximum prediction length of 512 tokens.

The validation environment uses six CPU threads and a 15-minute model retention period.

## 9. Remaining Milestones

### Milestone 5 — Security Defenses

- Input validation.
- Output validation.
- Tool permissions.
- Memory controls.
- Execution sandbox.

### Milestone 6 — API and Dashboard

- Integrate implemented defense controls.
- Display defense activity and evaluated security results.
- Verify defended experimental functionality.

### Milestone 7 — Experimental Evaluation

- Conduct repeated baseline and defended trials.
- Compare attack success and task completion rates.
- Measure false blocks and added latency.
- Analyze behavioral variability and limitations.
- Prepare the final research report and demonstration.

## 10. Running the Project

```bash
docker compose build
docker compose run --rm test
docker compose run --rm test ruff check .
docker compose run --rm test ruff format --check .
docker compose up -d
docker compose exec app agentsec check
curl http://127.0.0.1:8000/health
```

The dashboard is available at http://127.0.0.1:8000/. See [README.md](README.md) for model configuration and Docker setup.

The baseline must not be exposed publicly.

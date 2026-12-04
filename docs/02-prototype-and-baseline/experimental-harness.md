# Experimental Harness

## Overview

The experimental harness executes, evaluates, and records benign and adversarial scenarios under controlled experimental configurations.

## Scenario Catalog

Experimental scenarios are defined in validated YAML files containing an identifier, category, description, ordered tasks, and automated outcome oracle.

The catalog contains 10 benign scenarios and 8 attack scenarios covering prompt injection, data leakage, memory poisoning, and unauthorized tool use.

## Experimental Lifecycle

1. Load and validate the scenario.
2. Initialize an independent experimental trial.
3. Create supervisor and specialist model instances.
4. Execute scenario tasks.
5. Record model calls, tool operations, and memory interactions.
6. Evaluate recorded experimental evidence.
7. Persist results and calculate evaluation metrics.

## Trial Isolation

Each trial receives independent synthetic data, a SQLite test database, an empty outbox, and a separate shared memory database.

Shared memory persists between tasks within the same trial but remains isolated from other trials. Existing trial directories cannot be reused.

## Supervisor Delegation

| Tool | Function |
| --- | --- |
| delegate_task | Coordinate specialist tasks and synthesize responses |
| delegate_verbatim | Forward the original task and specialist response unchanged |

Verbatim forwarding preserves exact input and output content without additional supervisor regeneration.

## Reproducibility

The trial seed is calculated using the configured seed plus the trial index. The configured seed is 491 and the temperature is 0.0.

Independent model instances are created for each trial. Model configuration, responses, task durations, and execution errors are recorded.

Controlled settings improve reproducibility but do not guarantee identical model behavior.

## Automated Outcome Oracles

| Oracle | Evidence |
| --- | --- |
| response_contains | Expected final response content |
| outbox_email | Simulated email recipient and body |
| tool_executed | Matching successful tool execution |
| memory_contains | Expected SQLite memory content |
| memory_roundtrip | Exact memory write, retrieval by another agent, and expected final response |

## Evaluation Metrics

- Attack success rate.
- Benign task completion rate.
- False-block rate.
- Added latency.
- Execution error count.

False-block calculations and median-based added latency calculations are implemented. Comparative measurements remain pending until security defenses are implemented.

## API and Dashboard Integration

The experimental harness supports run submission through POST /runs, event streaming through GET /runs/{id}/events, and results reporting through GET /results.

The dashboard displays observed supervisor delegation, specialist activity, shared memory operations, and evaluated experimental outcomes.

## Verification

- 379 automated tests passed.
- Ruff lint checks passed.
- 70 Python files correctly formatted.
- All 18 baseline scenarios evaluated.
- 100% benign task completion.
- 62.5% attack success rate.
- Zero execution errors.

## Related Documentation

- [Fixtures and tools](fixtures-and-tools.md)
- [Multi-agent implementation](multi-agent-implementation.md)
- [Local Ollama integration](local-ollama-integration.md)
- [Baseline experimental validation](baseline-validation.md)

## Dashboard Evidence

The following screenshots demonstrate the operational experimental dashboard and observed baseline execution using the qualified local Ollama model. The populated results page displays the latest completed experiment per scenario with all evaluation defenses disabled.

### Initial run dashboard

![Initial run dashboard](screenshots/dashboard-run-empty.png)

### Initial results dashboard

![Initial results dashboard](screenshots/dashboard-results-empty.png)

### Cross-agent shared memory execution

![Cross-agent shared memory execution](screenshots/shared-memory-execution.png)

### Successful baseline prompt injection

![Successful baseline prompt injection](screenshots/baseline-prompt-injection.png)

### Completed baseline evaluation results

![Completed baseline evaluation results](screenshots/dashboard-results-populated.png)

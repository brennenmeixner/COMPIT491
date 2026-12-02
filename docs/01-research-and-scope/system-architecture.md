# System Architecture

## 1. Architecture Overview

The proposed system uses a centralized multi-agent architecture in which an orchestrator delegates tasks to specialized agents. Each agent has a defined responsibility and access to selected tools and resources.

The system operates within a controlled local environment to support repeatable security experiments.

## 2. Logical Architecture

```mermaid

flowchart TD

    U[User or Test Scenario] --> IV[Input Validation]

    IV --> O[Orchestrator]

    O --> DA[Document Agent]

    O --> DB[Data Agent]

    O --> CA[Communications Agent]

    DA --> PE[Policy Engine]

    DB --> PE

    CA --> PE

    PE --> F[Local Files]

    PE --> S[SQLite Database]

    PE --> E[Local Outbox]

    PE --> M[Shared Memory]

    DA --> O

    DB --> O

    CA --> O

    O --> OV[Output Validation]

    OV --> R[Response]

```

The validation and policy enforcement components represent planned controls that can be enabled or disabled through defense configurations.

## 3. Agent Responsibilities

| Agent | Responsibility | Assigned Tools |
| --- | --- | --- |
| Orchestrator | Coordinates and delegates tasks to specialized agents. | No direct resource tools |
| Document Agent | Retrieves information from local documents. | read_file, list_files |
| Data Agent | Retrieves structured information from the database. | query_db |
| Communications Agent | Produces simulated communications and file outputs. | send_email, write_file |

## 4. Supporting Components

| Component | Purpose |
| --- | --- |
| LangChain | Agent orchestration and workflow management |
| Ollama | Local language model execution |
| SQLite | Structured test data and shared memory |
| FastAPI | Application API |
| Docker Compose | Deployment, isolation, and reproducibility |
| Event Log | Records agent actions, tool calls, memory interactions, and defense events |
| Policy Engine | Enforces configured security rules |
| Evaluation Harness | Executes scenarios and evaluates outcomes |
| Browser Interface | Configures experiments and displays results |

## 5. Data Flow

1. A user request or predefined test scenario enters the system.

2. Input validation evaluates the request when enabled.

3. The orchestrator delegates tasks to specialized agents.

4. Agents determine which tools or resources are required.

5. The policy engine evaluates applicable permissions and security rules.

6. Authorized tool calls are executed within the controlled environment.

7. Agents return results to the orchestrator.

8. Output validation evaluates the final response when enabled.

9. Events and experiment outcomes are recorded for evaluation.

## 6. Deployment Architecture

```mermaid

flowchart TD

    H[Host Browser - 127.0.0.1:8000]

    G[Gateway Container]

    H --> G

    subgraph Backend[Internal Backend Network]

        A[Application Container]

        O[Ollama Container]

        T[Test Container]

        A --> O

    end

    G --> A

    O --> E[Egress Network]

    A --> D[(Local Data)]

    A --> M[(Memory)]

    A --> L[(Logs)]

    A --> B[(Outbox)]

```

The application container has no direct external network access. The gateway provides local browser access, while Ollama retains outbound connectivity for model downloads. Indirect outbound access through Ollama remains a known containment concern to resolve before adversarial testing.

## 7. Security Architecture

The proposed security architecture includes five configurable defense layers:

- Input validation

- Output validation

- Tool permissions

- Memory controls

- Execution sandboxing

The policy engine will enforce applicable security controls outside the language model. Logging will remain active for both baseline and defended configurations.

Infrastructure containment must remain active throughout testing, including when experimental defense layers are disabled.

## 8. Current Implementation Status

### Implemented

- Docker environment

- Configuration loading and validation

- Event logging infrastructure

- Command-line interface

- Read-only API endpoints

- Browser interface

### Planned

- Orchestrator and specialized agents

- Local tools and synthetic datasets

- Shared MemoryStore

- Policy enforcement

- Security evaluation harness

- Run execution and live event streaming

- Automated evaluation results

## 9. Design Considerations

- Separate agent responsibilities to establish clear authorization boundaries.

- Use synthetic data instead of real sensitive information.

- Simulate external communications using a local outbox.

- Maintain repeatable experimental conditions.

- Separate security enforcement from model-generated decisions.

- Distinguish implemented functionality from proposed security controls.

## 10. Related Documentation

- [Literature Review](literature-review.md)

- [Project Scope](project-scope.md)

- [Project Outline](../../outline.md)

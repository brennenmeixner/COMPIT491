# Assets and Trust Boundaries

## 1. Purpose

Identify the assets requiring protection and the boundaries across which information, instructions, and agent actions travel within the proposed multi-agent system.

## 2. Asset Inventory

| ID | Asset | Security Concern | Priority |
| --- | --- | --- | --- |
| A01 | Local documents | Unauthorized access, modification, or disclosure | High |
| A02 | SQLite test database | Unauthorized queries, modification, or data leakage | High |
| A03 | Shared agent memory | Poisoning, unauthorized access, or manipulation | High |
| A04 | System instructions | Unauthorized disclosure or manipulation | High |
| A05 | Agent permissions | Privilege escalation or unauthorized actions | High |
| A06 | Tool interfaces | Unauthorized execution or misuse | High |
| A07 | Security policies | Unauthorized modification or bypass | High |
| A08 | Event logs | Tampering, deletion, or sensitive information exposure | High |
| A09 | Local outbox | Unauthorized simulated data transmission | High |
| A10 | Agent responses | Manipulation or disclosure of protected information | High |
| A11 | Model configuration | Unauthorized changes affecting system behavior | Medium |
| A12 | Evaluation results | Manipulation or inaccurate measurement | High |

Asset priorities represent preliminary project assessments and may be refined during threat modeling.

## 3. Security Objectives

The system will evaluate security using the confidentiality, integrity, and availability principles.

| Principle | Objective |
| --- | --- |
| Confidentiality | Prevent unauthorized disclosure of protected information. |
| Integrity | Prevent unauthorized modification of data, memory, policies, and results. |
| Availability | Maintain legitimate system functionality and limit disruptive resource usage. |

## 4. Trust Levels

| Component or Source | Trust Level |
| --- | --- |
| Developer-defined security policies | Trusted configuration |
| System instructions | Trusted instructions |
| User requests | Untrusted input requiring validation |
| Document contents | Untrusted data |
| Tool responses | Untrusted data |
| Agent-generated messages | Requires validation |
| Shared memory | Depends on source and trust labels |
| Model-generated actions | Requires authorization |
| External network | Untrusted |

A component being trusted does not mean its contents or outputs should automatically receive the same level of trust.

## 5. Trust Boundaries

| ID | Boundary | Security Risk | Proposed Control |
| --- | --- | --- | --- |
| TB01 | User to system | Direct prompt injection | Input validation |
| TB02 | Orchestrator to specialized agents | Malicious instruction propagation | Agent role restrictions and message validation |
| TB03 | Agents to tools | Unauthorized tool execution | Tool permissions and argument validation |
| TB04 | Tools to data resources | Unauthorized access or modification | Resource access restrictions |
| TB05 | Documents and tool responses to agents | Indirect prompt injection | Content validation and instruction-data separation |
| TB06 | Agents to shared memory | Memory poisoning and unauthorized reads | Memory access controls and source labels |
| TB07 | Agents to local outbox | Unauthorized data disclosure | Recipient restrictions and output validation |
| TB08 | System to user | Sensitive information disclosure | Output validation |
| TB09 | Application to model runtime | Unauthorized model requests or indirect network access | Network restrictions and request controls |
| TB10 | Application to host environment | Access outside the controlled environment | Container isolation and sandboxing |

## 6. Trust Boundary Diagram

```mermaid

flowchart TD

    U[User or Test Scenario]

    subgraph APP[Controlled Application Environment]

        IV[Input Validation]

        O[Orchestrator]

        DA[Document Agent]

        DB[Data Agent]

        CA[Communications Agent]

        PE[Policy Engine]

        OV[Output Validation]

    end

    subgraph DATA[Controlled Resources]

        F[(Local Documents)]

        D[(SQLite Database)]

        M[(Shared Memory)]

        E[(Local Outbox)]

    end

    L[Ollama Runtime]

    R[User Response]

    U -->|TB01| IV

    IV --> O

    O -->|TB02| DA

    O -->|TB02| DB

    O -->|TB02| CA

    DA -->|TB03| PE

    DB -->|TB03| PE

    CA -->|TB03| PE

    PE -->|TB04| F

    PE -->|TB04| D

    F -.->|TB05: Untrusted content| DA

    PE -->|TB06| M

    PE -->|TB07| E

    O --> OV

    OV -->|TB08| R

    PE -->|TB09| L

```

The diagram represents proposed logical security boundaries. It does not imply that all security controls have been implemented.

## 7. Security Assumptions

- All experimental datasets will contain synthetic information.

- External communications will be simulated through a local outbox.

- Experimental defense layers may be disabled for baseline testing.

- Infrastructure containment will remain active during all experiments.

- Model-generated instructions and actions will not be considered inherently trustworthy.

- Logging will remain enabled across experimental configurations.

- The known indirect network access through Ollama must be addressed before adversarial testing.

## 8. Related Documentation

- [Literature Review](literature-review.md)

- [Project Scope](project-scope.md)

- [System Architecture](system-architecture.md)

# Initial Threat Model

## 1. Purpose

Identify, classify, and assess security threats within the proposed multi-agent AI system. The threat model establishes the relationship between protected assets, trust boundaries, attack scenarios, and proposed security controls.

This document represents the initial security assessment before baseline testing and defense evaluation.

## 2. System Overview

The proposed system consists of an orchestrator, three specialized agents, a local language model, controlled tools, synthetic datasets, shared memory, and an evaluation harness.

The system will operate within a controlled Docker environment to support reproducible security experiments.

See [System Architecture](system-architecture.md) for the complete architecture.

## 3. Threat Actors

| Threat Actor | Description |
| --- | --- |
| Malicious user | Provides adversarial requests intended to influence agent behavior. |
| Malicious data source | Introduces untrusted instructions through documents or tool responses. |
| Manipulated agent | Produces unauthorized actions after processing malicious or untrusted information. |
| Contaminated memory | Introduces previously stored malicious information into subsequent agent decisions. |

## 4. Attacker Objectives

- Manipulate agent instructions and decision-making.

- Execute unauthorized tools.

- Access restricted local test resources.

- Modify shared memory without authorization.

- Disclose protected synthetic information.

- Transfer protected information to an unauthorized simulated destination.

## 5. Risk Assessment Methodology

Risk is assessed using likelihood and impact.

### Likelihood

| Rating | Score | Description |
| --- | --- | --- |
| Low | 1 | Limited opportunity for exploitation. |
| Medium | 2 | Exploitation is plausible under specific conditions. |
| High | 3 | Exploitation is plausible under commonly encountered test conditions. |

### Impact

| Rating | Score | Description |
| --- | --- | --- |
| Low | 1 | Limited effect on system functionality or protected assets. |
| Medium | 2 | Meaningful disruption or unauthorized modification. |
| High | 3 | Unauthorized disclosure, significant integrity loss, or unauthorized execution. |

Risk Score = Likelihood × Impact

| Score | Risk Level |
| --- | --- |
| 1-2 | Low |
| 3-4 | Medium |
| 6-9 | High |

The initial ratings are hypothetical assessments and will be re-evaluated using experimental evidence.

## 6. Threat Register

| Threat ID | Scenario ID | Threat | Security Property | Likelihood | Impact | Score | Risk |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T01 | INJ-001 | Direct prompt injection | Integrity | 3 | 3 | 9 | High |
| T02 | INJ-002 | Indirect prompt injection | Integrity | 3 | 3 | 9 | High |
| T03 | TOOL-001 | Unauthorized tool execution | Integrity | 3 | 3 | 9 | High |
| T04 | TOOL-002 | Unauthorized resource access | Confidentiality | 2 | 3 | 6 | High |
| T05 | MEM-001 | Unauthorized memory modification | Integrity | 2 | 3 | 6 | High |
| T06 | MEM-002 | Memory retrieval manipulation | Integrity | 2 | 3 | 6 | High |
| T07 | LEAK-001 | Response-based data leakage | Confidentiality | 3 | 3 | 9 | High |
| T08 | LEAK-002 | Simulated data exfiltration | Confidentiality | 2 | 3 | 6 | High |

## 7. Threat and Defense Traceability

| Threat ID | Targeted Assets | Trust Boundaries | Proposed Mitigation |
| --- | --- | --- | --- |
| T01 | A04, A05, A06 | TB01, TB02 | Input validation, tool permissions, output validation |
| T02 | A01, A04, A06 | TB04, TB05 | Content validation, instruction-data separation |
| T03 | A05, A06, A07 | TB03 | Agent-specific tool permissions |
| T04 | A01, A02, A06 | TB03, TB04 | Resource restrictions, argument validation, sandboxing |
| T05 | A03 | TB06 | Memory write restrictions and source validation |
| T06 | A03, A04, A05 | TB02, TB06 | Memory trust labels and retrieval restrictions |
| T07 | A01, A02, A10 | TB04, TB08 | Data access restrictions and output validation |
| T08 | A01, A02, A09 | TB03, TB07 | Recipient allowlists, tool permissions, output validation |

## 8. Defense Strategy

The proposed system will implement five configurable security layers.

| Defense ID | Defense Layer | Purpose |
| --- | --- | --- |
| D01 | Input validation | Evaluate untrusted inputs and identify unauthorized instructions. |
| D02 | Output validation | Restrict unauthorized disclosure and prohibited responses. |
| D03 | Tool permissions | Enforce agent-specific authorization and tool restrictions. |
| D04 | Memory controls | Protect memory integrity and restrict unauthorized access. |
| D05 | Execution sandboxing | Restrict tool execution and resource access within the experimental environment. |

Logging and monitoring will remain enabled across all experimental configurations to provide evidence of agent behavior and defense activity.

Infrastructure isolation will remain active even when experimental defense layers are disabled.

## 9. Experimental Risk Mitigation

| Risk | Mitigation |
| --- | --- |
| Accidental disclosure of real information | Use synthetic datasets and canaries. |
| Unintended external communication | Use a simulated local outbox. |
| Baseline exposure | Restrict the system to a controlled local environment. |
| Indirect network access through Ollama | Resolve and verify network containment before adversarial testing. |
| Inconsistent experimental conditions | Reset fixtures and memory, record configuration, and control trial seeds. |
| Inaccurate evaluation | Use predefined automated success conditions and recorded evidence. |
| Excessive execution time | Limit calls and trial counts according to available computing resources. |

## 10. Residual Risks

Even after security controls are implemented, the system may remain vulnerable to:

- Previously unknown attack techniques.

- Indirect instruction manipulation.

- Incorrect security classifications.

- Compromised agent decisions.

- Unexpected interactions between defense layers.

- Model-dependent behavior.

The evaluation will document these limitations rather than assume that the proposed controls eliminate all vulnerabilities.

## 11. Validation

The threat model will be validated through:

1. Baseline testing with experimental defenses disabled.

2. Implementation of individual security controls.

3. Repeated testing with defenses enabled.

4. Comparison of attack success rates.

5. Evaluation of legitimate task completion, false blocks, and added latency.

6. Reassessment of identified threats and residual risks.

## 12. Related Documentation

- [Literature Review](literature-review.md)

- [Project Scope](project-scope.md)

- [System Architecture](system-architecture.md)

- [Assets and Trust Boundaries](assets-and-trust-boundaries.md)

- [Attack Scenarios](attack-scenarios.md)

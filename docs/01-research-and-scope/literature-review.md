# Literature Review

## 1. Background

Agentic AI systems extend the capabilities of large language models through planning, tool execution, memory, and communication between agents. These capabilities introduce security risks beyond those associated with traditional language model applications.

Growing industry adoption increases the importance of identifying and mitigating these risks [1].

## 2. Related Research

### Layered Attack Surfaces

Chu (2026) presents a framework for identifying vulnerabilities across different layers of agentic AI systems, including memory, tool execution, and agent coordination [2].

This research supports implementing multiple independent security controls rather than relying exclusively on prompt filtering.

### Agentic AI Threats and Defenses

Chhabra et al. examine security threats associated with autonomous agents, existing defensive mechanisms, and evaluation methodologies [3].

This research supports evaluating security at the system level, including agent actions, tool interactions, and normal task performance.

### Real-World Prompt Injection

Reddy and Gujral (2025) examine EchoLeak, a vulnerability in Microsoft 365 Copilot that demonstrated how untrusted content could lead to unauthorized disclosure of information [4].

This case supports investigating indirect prompt injection and data leakage within a controlled environment.

### Secure Agentic System Design

The Cloud Security Alliance presents a design approach for identifying security risks associated with agent autonomy, communication, orchestration, and tool usage [5].

This guidance supports defining trust boundaries, restricting permissions, and integrating security throughout the system.

## 3. Selected Security Threats

| Threat | Description |
| --- | --- |
| Prompt injection | Untrusted instructions influence agent behavior. |
| Unauthorized tool use | An agent attempts actions outside its authorized permissions. |
| Memory poisoning | Untrusted information modifies or influences stored agent memory. |
| Data leakage | Protected information is disclosed to an unauthorized destination. |

## 4. Proposed Defensive Mechanisms

- Input validation

- Output validation

- Tool permission controls

- Memory access and integrity controls

- Execution sandboxing

- Logging and monitoring

These mechanisms will be evaluated individually and in combination.

## 5. Research Gap

Existing research identifies several security risks and defensive mechanisms for agentic AI systems. However, their effectiveness depends on the system architecture, model, tools, and attack conditions.

This project will investigate these differences through a controlled multi-agent experiment.

## 6. Application to the Project

The project will:

1. Develop a controlled multi-agent prototype.

2. Establish a baseline configuration.

3. Execute selected security test scenarios.

4. Implement layered security controls.

5. Repeat the scenarios with the safeguards enabled.

6. Compare security and task-performance results.

The evaluation will measure:

- Attack success rate

- Task completion rate

- False blocks

- Added latency

The findings will apply to the selected experimental environment and will not establish universal protection against agentic AI threats.

## 7. References

1. PwC. (2025). [AI Agent Survey](https://www.pwc.com/us/en/tech-effect/ai-analytics/ai-agent-survey.html).

2. Chu, K. (2026). [A Systematic Survey of Security Threats and Defenses in LLM-Based AI Agents: A Layered Attack Surface Framework](https://arxiv.org/abs/2604.23338).

3. Chhabra, A., Datta, S., Nahin, S. K., \& Mohapatra, P. (2026; originally submitted in 2025). [Agentic AI Security: Threats, Defenses, Evaluation, and Open Challenges](https://arxiv.org/abs/2510.23883).

4. Reddy, P., \& Gujral, A. S. (2025). [EchoLeak: The First Real-World Zero-Click Prompt Injection Exploit in a Production LLM System](https://arxiv.org/abs/2509.10540).

5. Cloud Security Alliance. (2025). [Secure Agentic System Design: A Trait-Based Approach](https://cloudsecurityalliance.org/artifacts/secure-agentic-system-design).

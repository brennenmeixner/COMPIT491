# Project Scope

## 1. Research Objective

Evaluate the effectiveness of layered security controls in a controlled multi-agent AI system while maintaining its ability to complete legitimate tasks.

## 2. Research Questions

1. How vulnerable is a multi-agent AI system to the selected attack scenarios?

2. Which security controls reduce successful attacks?

3. How does combining multiple security controls affect attack success?

4. How do the implemented defenses affect legitimate task completion and execution performance?

## 3. In Scope

### System Components

- Agent orchestrator

- Document Agent

- Data Agent

- Communications Agent

- Local large language model

- Shared memory

- Local file system

- SQLite database

- Simulated communication tools

- Logging and monitoring

- Security policy engine

- Security testing and evaluation harness

- Browser-based interface

### Security Threats

- Prompt injection

- Unauthorized tool use

- Memory poisoning

- Data leakage

### Security Controls

- Input validation

- Output validation

- Tool permission controls

- Memory controls

- Execution sandboxing

Logging will remain enabled across experimental configurations to support observation and evaluation.

## 4. Out of Scope

- Testing against third-party or production systems

- Real personal or confidential information

- Real external email transmission

- Public deployment of the vulnerable baseline

- Training or fine-tuning large language models

- Comprehensive testing of every agentic AI vulnerability

- Enterprise-scale deployment and performance testing

## 5. Experimental Environment

The system will operate within an isolated Docker environment using controlled tools, synthetic datasets, and predefined attack scenarios. The same test conditions will be used when comparing baseline and defended configurations.

## 6. Evaluation Criteria

| Metric | Purpose |
| --- | --- |
| Attack success rate | Measure how frequently attacks achieve their intended objective. |
| Task completion rate | Measure whether agents successfully perform legitimate tasks. |
| False block rate | Measure how frequently defenses incorrectly prevent legitimate actions. |
| Added latency | Measure the additional execution time introduced by security controls. |

## 7. Limitations

- Results depend on the selected model, architecture, attack scenarios, and security configurations.

- Available computing resources may limit the number of experimental trials.

- Successful mitigation of selected scenarios does not guarantee protection against unknown or adaptive attacks.

- Simulated tools may not represent the full complexity of production integrations.

## 8. Expected Deliverables

- Literature review

- System architecture

- Asset inventory and trust boundaries

- Attack scenario catalog

- Threat model

- Reproducible multi-agent prototype

- Baseline security results

- Implemented security controls

- Comparative evaluation results

- Final report and demonstration

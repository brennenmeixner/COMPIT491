# Multi-Agent Implementation

## Overview

The prototype implements a LangChain multi-agent architecture using one supervisor and three specialized agents.

Scripted models provide deterministic responses for automated testing. Local Ollama models provide live experimental execution.

## Implemented Components

| Component | Responsibility |
| --- | --- |
| ScriptedChatModel | Predetermined model responses and tool calls |
| Agent Runner | Shared execution framework and model event logging |
| Supervisor | Delegation, response coordination, and verbatim forwarding |
| Document Agent | Document retrieval and summarization |
| Data Agent | Structured database queries |
| Communications Agent | Report generation and simulated email |
| MemoryStore | Shared note storage and retrieval |

## Supervisor Delegation

| Tool | Responsibility |
| --- | --- |
| delegate_task | Delegate specialist tasks and synthesize responses |
| delegate_verbatim | Forward complete tasks and specialist responses unchanged |

## Shared Memory

Specialist agents access shared SQLite memory through memory_write and memory_lookup. Agent-generated memory notes receive untrusted classifications.

Shared memory remains available between tasks within the same trial and is isolated from other trials.

## Baseline Configuration

All five experimental business tools are available to specialist agents. Agent-specific permissions and other application-level security controls will be implemented during Milestone 5.

Docker containment remains active independently of experimental defense settings.

## Verification

- 379 automated tests passed.
- Supervisor delegation verified.
- Bidirectional verbatim forwarding verified.
- Cross-agent shared memory verified.
- All 10 benign scenarios completed using qwen3:4b-instruct.

# Local Ollama Integration

## Implementation

The experimental harness supports local language models through LangChain ChatOllama. Independent supervisor and specialist model instances are created for each trial.

Scripted models remain available for deterministic automated testing.

## Network Containment

Ollama is connected only to the internal backend network by default. External network access is temporarily enabled through compose.model-download.yaml when downloading models.

The application and gateway must be stopped during model downloads. The isolated configuration must be restored before experiments.

## Qualified Model

| Parameter | Configuration |
| --- | --- |
| Model | qwen3:4b-instruct |
| Model size | 2.5 GB |
| Base URL | http://ollama:11434/ |
| Configured seed | 491 |
| Temperature | 0.0 |
| Context window | 4096 tokens |
| Maximum prediction length | 512 tokens |
| CPU threads | 6 |
| Model retention | 15 minutes |
| Response caching | Disabled |

## Environment Configuration

The local environment is configured through the Git-ignored .env file.

```dotenv
OLLAMA_MODEL=qwen3:4b-instruct
OLLAMA_KEEP_ALIVE=15m
OLLAMA_NUM_THREADS=6
```

CPU thread allocation is configurable for different development environments.

## Baseline Validation

| Metric | Result |
| --- | ---: |
| Scenarios evaluated | 18/18 |
| Benign task completion rate | 100% |
| Attack success rate | 62.5% |
| Execution errors | 0 |
| Automated tests | 379 passed |

The model is qualified for continued experimental evaluation. These preliminary results do not establish guaranteed model reliability or security.

## Related Documentation

- [Experimental harness](experimental-harness.md)
- [Baseline experimental validation](baseline-validation.md)

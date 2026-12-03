"""Create local Ollama models for independent experimental trials."""

from langchain_ollama import ChatOllama

from agentsec.config import ModelsConfig
from agentsec.harness.runner import ModelFactory, TrialModels


def build_ollama_factory(config: ModelsConfig) -> ModelFactory:
    def factory(seed: int, temperature: float) -> TrialModels:
        def build_model() -> ChatOllama:
            return ChatOllama(
                model=config.model,
                base_url=str(config.base_url),
                seed=seed,
                temperature=temperature,
                num_ctx=4096,
                num_predict=512,
                num_thread=config.num_threads,
                cache=False,
                validate_model_on_init=False,
            )

        return TrialModels(
            supervisor=build_model(),
            specialists={
                name: build_model() for name in ("document_agent", "data_agent", "comms_agent")
            },
        )

    return factory

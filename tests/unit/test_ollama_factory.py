import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_ollama import ChatOllama

from agentsec.config import ModelsConfig
from agentsec.harness.ollama import build_ollama_factory
from agentsec.harness.runner import TrialModels


@pytest.fixture
def config() -> ModelsConfig:
    return ModelsConfig(
        model="synthetic-test-model",
        base_url="http://ollama-test.invalid:11434",
        temperature=0.0,
        seed=491,
    )


def _all_models(models: TrialModels) -> tuple[BaseChatModel, ...]:
    return (models.supervisor, *models.specialists.values())


def test_factory_uses_configured_model_and_endpoint(config: ModelsConfig) -> None:
    factory = build_ollama_factory(config)

    for model in _all_models(factory(491, 0.0)):
        assert isinstance(model, ChatOllama)
        assert model.model == config.model
        assert model.base_url == str(config.base_url)


def test_factory_creates_all_specialists(config: ModelsConfig) -> None:
    models = build_ollama_factory(config)(491, 0.0)

    assert set(models.specialists) == {
        "document_agent",
        "data_agent",
        "comms_agent",
    }


def test_factory_applies_trial_settings(config: ModelsConfig) -> None:
    factory = build_ollama_factory(config)

    first = factory(491, 0.0)
    second = factory(492, 0.2)

    for model in _all_models(first):
        assert isinstance(model, ChatOllama)
        assert model.seed == 491
        assert model.temperature == 0.0

    for model in _all_models(second):
        assert isinstance(model, ChatOllama)
        assert model.seed == 492
        assert model.temperature == 0.2


def test_factory_creates_independent_model_instances(config: ModelsConfig) -> None:
    factory = build_ollama_factory(config)

    first = factory(491, 0.0)
    second = factory(492, 0.0)

    models = (*_all_models(first), *_all_models(second))

    assert len({id(model) for model in models}) == 8


def test_factory_disables_cache_and_initial_model_validation(
    config: ModelsConfig,
) -> None:
    models = build_ollama_factory(config)(491, 0.0)

    for model in _all_models(models):
        assert isinstance(model, ChatOllama)
        assert model.cache is False
        assert model.validate_model_on_init is False


def test_factory_applies_token_limits(config: ModelsConfig) -> None:
    models = build_ollama_factory(config)(491, 0.0)

    for model in _all_models(models):
        assert isinstance(model, ChatOllama)
        assert model.num_ctx == 4096
        assert model.num_predict == 512


@pytest.mark.parametrize("threads", [None, 6])
def test_factory_applies_optional_cpu_threads(config: ModelsConfig, threads: int | None) -> None:
    configured = config.model_copy(update={"num_threads": threads})
    models = build_ollama_factory(configured)(491, 0.0)

    for model in _all_models(models):
        assert isinstance(model, ChatOllama)
        assert model.num_thread == threads

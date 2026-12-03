from collections.abc import Sequence
from typing import Any, Self

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import PrivateAttr


class ScriptedModelExhausted(RuntimeError):
    """Raised when no scripted responses remain."""


class ScriptedChatModel(BaseChatModel):
    responses: tuple[AIMessage, ...]
    cache: bool = False

    _position: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "scripted-stub"

    @property
    def remaining(self) -> int:
        return len(self.responses) - self._position

    def bind_tools(
        self,
        tools: Sequence[object],
        **kwargs: Any,
    ) -> Self:
        # Tool execution and permissions are handled outside the model.
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        if self.remaining == 0:
            raise ScriptedModelExhausted("No scripted model responses remain.")

        response = self.responses[self._position].model_copy(deep=True)
        self._position += 1

        return ChatResult(generations=[ChatGeneration(message=response)])

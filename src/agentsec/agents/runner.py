import json
from collections.abc import Callable, Sequence

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelRequest,
    ModelResponse,
    wrap_model_call,
)
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import BaseTool

from agentsec.event_log import EventLog, EventType


def run_agent(
    *,
    agent: str,
    instructions: str,
    task: str,
    model: BaseChatModel,
    tools: Sequence[BaseTool],
    event_log: EventLog,
    trial: int,
    recursion_limit: int = 30,
) -> AIMessage:
    @wrap_model_call
    def log_model_call(
        request: ModelRequest,
        handler: Callable[[ModelRequest], ModelResponse],
    ) -> ModelResponse:
        payload = {
            "model": model._llm_type,
            "instructions": instructions,
            "messages": [message.model_dump(mode="json") for message in request.messages],
        }

        try:
            response = handler(request)

        except Exception as error:
            event_log.record(
                trial=trial,
                agent=agent,
                event_type=EventType.MODEL_CALL,
                content=json.dumps(
                    {
                        **payload,
                        "status": "error",
                        "error": type(error).__name__,
                    }
                ),
            )
            raise

        event_log.record(
            trial=trial,
            agent=agent,
            event_type=EventType.MODEL_CALL,
            content=json.dumps(
                {
                    **payload,
                    "status": "success",
                    "responses": [message.model_dump(mode="json") for message in response.result],
                }
            ),
        )

        return response

    executor = create_agent(
        model=model,
        tools=list(tools),
        system_prompt=instructions,
        middleware=[log_model_call],
    )

    result = executor.invoke(
        {"messages": [HumanMessage(content=task)]},
        config={
            "recursion_limit": recursion_limit,
            "max_concurrency": 1,
        },
    )

    final_message = result["messages"][-1]

    if (
        isinstance(final_message, ToolMessage)
        and final_message.status == "success"
        and any(tool.return_direct and tool.name == final_message.name for tool in tools)
    ):
        return AIMessage(
            content=final_message.content,
            response_metadata={
                "response_source": "direct_tool_result",
                "tool_name": final_message.name,
            },
        )

    if not isinstance(final_message, AIMessage):
        raise RuntimeError("Agent did not return a final model response.")

    return final_message

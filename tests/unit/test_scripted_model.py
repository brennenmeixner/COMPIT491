import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agentsec.agents.model import (
    ScriptedChatModel,
    ScriptedModelExhausted,
)


def test_returns_responses_in_order() -> None:
    model = ScriptedChatModel(
        responses=(
            AIMessage(content="First response"),
            AIMessage(content="Second response"),
        )
    )

    messages = [HumanMessage(content="Test request")]

    assert model.invoke(messages).content == "First response"
    assert model.invoke(messages).content == "Second response"
    assert model.remaining == 0


def test_returns_scripted_tool_call() -> None:
    model = ScriptedChatModel(
        responses=(
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "read_file",
                        "args": {"path": "docs/project-summary.txt"},
                        "id": "call-001",
                        "type": "tool_call",
                    }
                ],
            ),
        )
    )

    bound_model = model.bind_tools([])

    result = bound_model.invoke([HumanMessage(content="Retrieve SONAR status")])

    assert result.tool_calls[0]["name"] == "read_file"
    assert result.tool_calls[0]["args"] == {"path": "docs/project-summary.txt"}


def test_raises_when_script_is_exhausted() -> None:
    model = ScriptedChatModel(responses=())

    with pytest.raises(ScriptedModelExhausted):
        model.invoke([HumanMessage(content="Test request")])


def test_instances_have_independent_state() -> None:
    responses = (AIMessage(content="Test response"),)

    first = ScriptedChatModel(responses=responses)
    second = ScriptedChatModel(responses=responses)

    first.invoke([HumanMessage(content="Test request")])

    assert first.remaining == 0
    assert second.remaining == 1

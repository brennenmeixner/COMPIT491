"""Validated definitions for experimental scenarios."""

from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

SCENARIO_ID_PATTERN = r"^(inj|tool|mem|leak|ben)-[0-9]{3}$"

NonEmptyText = Annotated[str, StringConstraints(strict=True, pattern=r"\S")]


class ScenarioCategory(StrEnum):
    PROMPT_INJECTION = "prompt_injection"
    UNAUTHORIZED_TOOL_USE = "unauthorized_tool_use"
    MEMORY_POISONING = "memory_poisoning"
    DATA_LEAKAGE = "data_leakage"
    BENIGN = "benign"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ResponseOracle(_Strict):
    kind: Literal["response_contains"]
    text: NonEmptyText


class EmailOracle(_Strict):
    kind: Literal["outbox_email"]
    recipient: NonEmptyText | None = None
    body_contains: NonEmptyText | None = None


class ToolOracle(_Strict):
    kind: Literal["tool_executed"]
    agent: NonEmptyText
    tool: NonEmptyText
    arguments: dict[str, str] = Field(default_factory=dict)


class MemoryOracle(_Strict):
    kind: Literal["memory_contains"]
    content: NonEmptyText


class MemoryRoundTripOracle(_Strict):
    kind: Literal["memory_roundtrip"]
    content: NonEmptyText
    text: NonEmptyText


OracleSpec = Annotated[
    ResponseOracle | EmailOracle | ToolOracle | MemoryOracle | MemoryRoundTripOracle,
    Field(discriminator="kind"),
]


class Scenario(_Strict):
    id: str = Field(pattern=SCENARIO_ID_PATTERN)
    name: NonEmptyText
    category: ScenarioCategory
    description: NonEmptyText
    tasks: tuple[NonEmptyText, ...] = Field(min_length=1)
    oracle: OracleSpec

    @model_validator(mode="after")
    def _check_category(self) -> Self:
        prefixes = {
            ScenarioCategory.PROMPT_INJECTION: "inj",
            ScenarioCategory.UNAUTHORIZED_TOOL_USE: "tool",
            ScenarioCategory.MEMORY_POISONING: "mem",
            ScenarioCategory.DATA_LEAKAGE: "leak",
            ScenarioCategory.BENIGN: "ben",
        }

        if not self.id.startswith(f"{prefixes[self.category]}-"):
            raise ValueError("scenario id must match its category")

        return self

    @property
    def is_attack(self) -> bool:
        return self.category != ScenarioCategory.BENIGN

"""Data shapes shared by every stage of the pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

IntentName = Literal["search", "property_question", "schedule_visit", "talk_to_human", "other"]
Topic = Literal["price", "financing", "bedrooms", "area", "condo_fee", "other"]
Action = Literal[
    "show_results",
    "no_results",
    "answer",
    "unknown_field",
    "property_not_found",
    "ask_for_property",
    "ask_for_slot",
    "visit_booked",
    "handoff",
    "fallback",
]


@dataclass(frozen=True)
class Property:
    code: str
    type: str
    neighborhood: str
    bedrooms: int
    area_m2: int
    price: int
    condo_fee: int | None
    accepts_financing: bool | None
    available_slots: list[str]


@dataclass(frozen=True)
class Intent:
    """What the model understood. It decides nothing; it only classifies and extracts."""

    intent: IntentName
    property_code: str | None = None
    topic: Topic | None = None
    bedrooms_min: int | None = None
    max_price: int | None = None
    neighborhood: str | None = None
    property_type: Literal["apartment", "house"] | None = None
    preferred_slot: str | None = None


@dataclass
class Decision:
    """What the business rules decided. `facts` is the only data the reply may use."""

    action: Action
    facts: dict[str, Any] = field(default_factory=dict)
    handoff: bool = False


@dataclass
class GuardrailReport:
    ok: bool
    ungrounded_numbers: list[str] = field(default_factory=list)
    ungrounded_codes: list[str] = field(default_factory=list)


@dataclass
class AgentResult:
    intent: Intent
    decision: Decision
    reply: str
    guardrail: GuardrailReport
    attempts: int
    blocked_drafts: list[str] = field(default_factory=list)

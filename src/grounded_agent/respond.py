"""Stage 3: write the reply from the rules' facts.

- ClaudeResponder: the real one. It only sees the facts the rules produced.
- TemplateResponder: deterministic replies, used offline and as the safe fallback
  when the guardrail blocks the model twice.
- HallucinatingResponder: a test double that invents a number on purpose, to prove
  the guardrail catches it.
"""

from __future__ import annotations

import json
from typing import Protocol

from .models import Decision

RESPOND_SYSTEM = """You are the WhatsApp assistant of a real estate agency.
Write the reply to the customer in at most three short sentences.

Use only the facts in <facts>. Every price, size, fee, time and property code you
mention must appear there. If the facts don't answer the question, say you will
confirm with an agent. Never promise anything the facts don't say."""


class Responder(Protocol):
    def respond(self, message: str, decision: Decision, feedback: str | None = None) -> str: ...


class ClaudeResponder:
    def __init__(self, llm) -> None:
        self.llm = llm

    def respond(self, message: str, decision: Decision, feedback: str | None = None) -> str:
        user = (
            f"<customer_message>{message}</customer_message>\n"
            f"<action>{decision.action}</action>\n"
            f"<facts>{json.dumps(decision.facts, ensure_ascii=False)}</facts>"
        )
        if feedback:
            user += f"\n<previous_attempt_rejected>{feedback}</previous_attempt_rejected>"
        return self.llm.text(system=RESPOND_SYSTEM, user=user)


class TemplateResponder:
    def respond(self, message: str, decision: Decision, feedback: str | None = None) -> str:
        f = decision.facts
        match decision.action:
            case "show_results":
                items = "; ".join(
                    f"{p['code']}: {p['bedrooms']}-bedroom {p['type']} in {p['neighborhood']}, ${p['price']:,}"
                    for p in f["properties"]
                )
                return f"Here is what I found: {items}. Want details or a viewing for any of them?"
            case "no_results":
                return "I couldn't find anything with those filters. Want me to widen the search?"
            case "answer":
                return _answer(f)
            case "unknown_field":
                return f"I don't have that information for {f['code']} yet. I'll confirm with an agent and get back to you."
            case "property_not_found":
                return f"I couldn't find a property with code {f['code']}. Could you double-check it?"
            case "ask_for_property":
                return "Which property are you asking about? The code is two letters and four digits, on the listing."
            case "ask_for_slot":
                return f"For {f['code']} we have: {', '.join(f['available_slots'])}. Which one works for you?"
            case "visit_booked":
                return f"Done! Your viewing of {f['code']} is booked for {f['slot']}."
            case "handoff":
                return "I'm passing you to one of our agents, who will reply here shortly."
            case _:
                return "Sorry, I didn't get that. Are you looking for a property or asking about one?"


def _answer(f: dict) -> str:
    code = f["code"]
    if "price" in f:
        return f"{code} is listed at ${f['price']:,}."
    if "accepts_financing" in f:
        return f"{code} {'accepts' if f['accepts_financing'] else 'does not accept'} financing."
    if "bedrooms" in f:
        return f"{code} has {f['bedrooms']} bedrooms."
    if "area_m2" in f:
        return f"{code} has {f['area_m2']} m²."
    if "condo_fee" in f:
        return f"The condo fee for {code} is ${f['condo_fee']:,} per month."
    return f"I'll confirm that detail about {code} with an agent."


class HallucinatingResponder(TemplateResponder):
    """Adds a plausible but invented figure on the first attempt only."""

    def respond(self, message: str, decision: Decision, feedback: str | None = None) -> str:
        reply = super().respond(message, decision, feedback)
        if feedback is None:
            reply += " Taxes are around $1,240 a year and it's a 7-minute walk to the metro."
        return reply

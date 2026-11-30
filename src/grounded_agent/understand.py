"""Stage 1: turn a customer message into an Intent.

Two implementations share one interface:
- ClaudeUnderstander: the real one, using structured outputs so the result always
  matches the schema.
- KeywordUnderstander: a deterministic stand-in so the pipeline, tests and CI run
  without an API key. It is not meant to be smart.
"""

from __future__ import annotations

import json
import re
from typing import Protocol

from .models import Intent

def _nullable(schema: dict) -> dict:
    return {"anyOf": [schema, {"type": "null"}]}


INTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "intent": {
            "type": "string",
            "enum": ["search", "property_question", "schedule_visit", "talk_to_human", "other"],
        },
        "property_code": _nullable({"type": "string", "description": "Two letters + four digits, e.g. AP0101"}),
        "topic": _nullable(
            {"type": "string", "enum": ["price", "financing", "bedrooms", "area", "condo_fee", "other"]}
        ),
        "bedrooms_min": _nullable({"type": "integer"}),
        "max_price": _nullable({"type": "integer"}),
        "neighborhood": _nullable({"type": "string"}),
        "property_type": _nullable({"type": "string", "enum": ["apartment", "house"]}),
        "preferred_slot": _nullable({"type": "string", "description": "Day + time, e.g. 'Thu 15:00'"}),
    },
    "required": [
        "intent",
        "property_code",
        "topic",
        "bedrooms_min",
        "max_price",
        "neighborhood",
        "property_type",
        "preferred_slot",
    ],
    "additionalProperties": False,
}

UNDERSTAND_SYSTEM = """You classify messages a real estate agency receives on WhatsApp.
Return only what the customer actually said. Do not infer prices, codes or times
that are not in the message; use null instead. Prices are plain integers
("400k" -> 400000). Days use three letters (Mon, Tue, ...) and times use HH:MM."""


class Understander(Protocol):
    def understand(self, message: str) -> Intent: ...


class ClaudeUnderstander:
    def __init__(self, llm) -> None:
        self.llm = llm

    def understand(self, message: str) -> Intent:
        raw = self.llm.json(system=UNDERSTAND_SYSTEM, user=message, schema=INTENT_SCHEMA)
        return Intent(**json.loads(raw))


class KeywordUnderstander:
    _code = re.compile(r"\b([A-Za-z]{2}\d{4})\b")
    _beds = re.compile(r"(\d+)\s*(?:\+\s*)?(?:bed|bedroom)")
    _price = re.compile(r"(?:under|below|up to|max)\s*\$?\s*(\d+(?:[.,]\d{3})*)\s*(k)?", re.I)
    _slot = re.compile(r"\b(mon|tue|wed|thu|fri|sat|sun)\w*\s+(?:at\s+)?(\d{1,2}:\d{2})", re.I)
    _neighborhoods = ("riverside", "oak park", "downtown")

    def understand(self, message: str) -> Intent:
        text = message.lower()
        code_match = self._code.search(message)
        code = code_match.group(1).upper() if code_match else None

        if any(w in text for w in ("human", "real person", "an agent", "talk to someone")):
            return Intent("talk_to_human", property_code=code)
        if any(w in text for w in ("visit", "viewing", "see it", "schedule", "book")):
            slot = self._slot.search(message)
            preferred = f"{slot.group(1)[:3].title()} {slot.group(2).zfill(5)}" if slot else None
            return Intent("schedule_visit", property_code=code, preferred_slot=preferred)
        if code:
            return Intent("property_question", property_code=code, topic=self._topic(text))
        if any(w in text for w in ("looking for", "search", "options", "apartment", "house", "bedroom")):
            beds = self._beds.search(text)
            price = self._price.search(message)
            max_price = None
            if price:
                max_price = int(re.sub(r"[.,]", "", price.group(1))) * (1000 if price.group(2) else 1)
            hood = next((h.title() for h in self._neighborhoods if h in text), None)
            return Intent(
                "search",
                bedrooms_min=int(beds.group(1)) if beds else None,
                max_price=max_price,
                neighborhood=hood,
                property_type="house" if "house" in text else "apartment" if "apartment" in text else None,
            )
        return Intent("other")

    @staticmethod
    def _topic(text: str) -> str:
        if "financ" in text or "mortgage" in text:
            return "financing"
        if "condo" in text or "hoa" in text or "fee" in text:
            return "condo_fee"
        if "price" in text or "cost" in text or "how much" in text:
            return "price"
        if "bedroom" in text:
            return "bedrooms"
        if "area" in text or "size" in text or "m²" in text:
            return "area"
        return "other"

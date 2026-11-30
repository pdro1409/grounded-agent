"""Business rules: plain, deterministic, testable code. The LLM never runs here."""

from __future__ import annotations

from dataclasses import asdict

from .models import Decision, Intent, Property

MAX_RESULTS = 3


def decide(intent: Intent, catalog: dict[str, Property]) -> Decision:
    if intent.intent == "search":
        return _search(intent, catalog)
    if intent.intent == "property_question":
        return _question(intent, catalog)
    if intent.intent == "schedule_visit":
        return _schedule(intent, catalog)
    if intent.intent == "talk_to_human":
        return Decision("handoff", handoff=True)
    return Decision("fallback")


def _search(intent: Intent, catalog: dict[str, Property]) -> Decision:
    matches = [
        p
        for p in catalog.values()
        if (intent.bedrooms_min is None or p.bedrooms >= intent.bedrooms_min)
        and (intent.max_price is None or p.price <= intent.max_price)
        and (intent.property_type is None or p.type == intent.property_type)
        and (intent.neighborhood is None or p.neighborhood.lower() == intent.neighborhood.lower())
    ]
    matches.sort(key=lambda p: p.price)
    if not matches:
        return Decision("no_results", facts={"filters": _filters(intent)})
    listed = [
        {k: v for k, v in asdict(p).items() if k in ("code", "type", "neighborhood", "bedrooms", "price")}
        for p in matches[:MAX_RESULTS]
    ]
    return Decision("show_results", facts={"filters": _filters(intent), "properties": listed})


def _question(intent: Intent, catalog: dict[str, Property]) -> Decision:
    prop = _lookup(intent, catalog)
    if isinstance(prop, Decision):
        return prop
    field_name = {
        "price": "price",
        "financing": "accepts_financing",
        "bedrooms": "bedrooms",
        "area": "area_m2",
        "condo_fee": "condo_fee",
    }.get(intent.topic or "other")
    if field_name is None:
        return Decision("unknown_field", facts={"code": prop.code, "topic": intent.topic}, handoff=True)
    value = getattr(prop, field_name)
    if value is None:
        # Missing data is never guessed: the agent says it will check and hands off.
        return Decision("unknown_field", facts={"code": prop.code, "topic": intent.topic}, handoff=True)
    return Decision("answer", facts={"code": prop.code, "topic": intent.topic, field_name: value})


def _schedule(intent: Intent, catalog: dict[str, Property]) -> Decision:
    prop = _lookup(intent, catalog)
    if isinstance(prop, Decision):
        return prop
    if not prop.available_slots:
        return Decision("handoff", facts={"code": prop.code, "reason": "no_open_slots"}, handoff=True)
    slot = _match_slot(intent.preferred_slot, prop.available_slots)
    if slot is None:
        return Decision("ask_for_slot", facts={"code": prop.code, "available_slots": prop.available_slots})
    return Decision("visit_booked", facts={"code": prop.code, "slot": slot})


def _lookup(intent: Intent, catalog: dict[str, Property]) -> Property | Decision:
    if not intent.property_code:
        return Decision("ask_for_property")
    prop = catalog.get(intent.property_code.upper())
    if prop is None:
        return Decision("property_not_found", facts={"code": intent.property_code.upper()})
    return prop


def _match_slot(preferred: str | None, slots: list[str]) -> str | None:
    if not preferred:
        return None
    wanted = preferred.lower().replace(" ", "")
    for slot in slots:
        if slot.lower().replace(" ", "") == wanted:
            return slot
    return None


def _filters(intent: Intent) -> dict[str, object]:
    raw = {
        "bedrooms_min": intent.bedrooms_min,
        "max_price": intent.max_price,
        "neighborhood": intent.neighborhood,
        "property_type": intent.property_type,
    }
    return {k: v for k, v in raw.items() if v is not None}

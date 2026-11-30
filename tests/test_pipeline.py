from grounded_agent import GroundedAgent, HallucinatingResponder, Intent, KeywordUnderstander, TemplateResponder
from grounded_agent.catalog import load_catalog
from grounded_agent.rules import decide

CATALOG = load_catalog()


def test_missing_field_is_never_guessed():
    decision = decide(Intent("property_question", property_code="AP0103", topic="financing"), CATALOG)
    assert decision.action == "unknown_field"
    assert decision.handoff


def test_unknown_slot_asks_instead_of_booking():
    decision = decide(Intent("schedule_visit", property_code="AP0101", preferred_slot="Mon 09:00"), CATALOG)
    assert decision.action == "ask_for_slot"


def test_search_filters_and_sorts_by_price():
    decision = decide(Intent("search", bedrooms_min=3, max_price=800000), CATALOG)
    assert [p["code"] for p in decision.facts["properties"]] == ["AP0102", "HO0202"]


def test_search_respects_property_type():
    decision = decide(Intent("search", max_price=800000, property_type="house"), CATALOG)
    assert [p["code"] for p in decision.facts["properties"]] == ["HO0202"]


def test_guardrail_blocks_hallucination_and_recovers():
    agent = GroundedAgent(KeywordUnderstander(), HallucinatingResponder(), CATALOG)
    result = agent.handle("What's the price of AP0102?")
    assert len(result.blocked_drafts) == 1
    assert "1,240" in result.blocked_drafts[0]
    assert "1,240" not in result.reply
    assert result.guardrail.ok


def test_template_replies_are_always_grounded():
    agent = GroundedAgent(KeywordUnderstander(), TemplateResponder(), CATALOG)
    for message in (
        "Looking for a 2 bedroom apartment in Riverside",
        "Does HO0201 accept financing?",
        "Can I book a viewing of AP0101 on Thursday at 15:00?",
        "I want to schedule a visit",
    ):
        result = agent.handle(message)
        assert result.guardrail.ok, (message, result.reply)
        assert result.attempts == 1

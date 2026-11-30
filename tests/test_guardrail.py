from grounded_agent.guardrail import check

FACTS = {"code": "AP0101", "price": 420000, "available_slots": ["Tue 10:00", "Thu 15:00"]}


def test_accepts_numbers_from_facts_in_any_format():
    for reply in (
        "AP0101 is listed at $420,000.",
        "AP0101 is listed at R$ 420.000.",
        "AP0101 is listed at 420000.",
        "AP0101 is about 420k.",
    ):
        assert check(reply, FACTS, "price?").ok, reply


def test_blocks_invented_number():
    report = check("AP0101 is $420,000 and taxes are $1,240 a year.", FACTS, "price?")
    assert not report.ok
    assert report.ungrounded_numbers == ["1,240"]


def test_blocks_invented_property_code():
    report = check("You may also like AP0777.", FACTS, "price?")
    assert not report.ok
    assert report.ungrounded_codes == ["AP0777"]


def test_accepts_numbers_the_customer_said():
    assert check("Got it, 3 bedrooms under 500k.", {}, "3 bedrooms under 500k please").ok


def test_times_match_with_or_without_leading_zero():
    facts = {"code": "HO0201", "slot": "Sat 09:00"}
    assert check("Booked HO0201 for Saturday at 9:00.", facts, "book it").ok
    assert not check("Booked HO0201 for Saturday at 10:00.", facts, "book it").ok


def test_area_unit_is_not_a_number():
    assert check("AP0101 has 68 m2.", {"code": "AP0101", "area_m2": 68}, "area?").ok

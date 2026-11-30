"""Grounding guardrail: a reply may only mention numbers and property codes that
came from the rules' facts or from the customer's own message.

The check is deliberately dumb and deterministic. It does not ask a model whether
the reply "looks right"; it refuses to send any figure nobody can trace back.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from .models import GuardrailReport

# 420,000 | 420.000 | 420000 | 9:00 | 68 | 3
_NUMBER = re.compile(r"\d+(?:[.,]\d{3})*(?:[.,]\d+)?")
_CODE = re.compile(r"\b[A-Z]{2}\d{4}\b")
_TIME = re.compile(r"\b\d{1,2}:\d{2}\b")


def check(reply: str, facts: dict[str, Any], customer_message: str) -> GuardrailReport:
    allowed_numbers = _numbers_in(_walk(facts)) | _numbers_in([customer_message])
    allowed_codes = set(_CODE.findall(" ".join(str(v) for v in _walk(facts)))) | set(
        _CODE.findall(customer_message.upper())
    )

    reply_without_codes = _CODE.sub(" ", reply)
    ungrounded_numbers = sorted(
        {n for n in _raw_numbers(reply_without_codes) if _normalize(n) not in allowed_numbers}
    )
    ungrounded_codes = sorted({c for c in _CODE.findall(reply) if c not in allowed_codes})
    return GuardrailReport(
        ok=not ungrounded_numbers and not ungrounded_codes,
        ungrounded_numbers=ungrounded_numbers,
        ungrounded_codes=ungrounded_codes,
    )


def _raw_numbers(text: str) -> list[str]:
    text = re.sub(r"(?i)(?<=\d)\s?m2\b|(?<=\s)m2\b", " m ", text)  # "68 m2" is an area, not the number 2
    times = _TIME.findall(text)
    text = _TIME.sub(" ", text)
    return times + _NUMBER.findall(text)


def _numbers_in(values: Iterable[Any]) -> set[str]:
    allowed: set[str] = set()
    for value in values:
        if isinstance(value, bool):
            continue
        if isinstance(value, (int, float)):
            allowed |= _variants(int(value))
            continue
        for raw in _raw_numbers(_CODE.sub(" ", str(value))):
            norm = _normalize(raw)
            allowed.add(norm)
            if norm.isdigit():
                allowed |= _variants(int(norm))
    return allowed


def _variants(n: int) -> set[str]:
    """420000 may legitimately be written as 420,000, 420.000 or "420k"/"420 thousand"."""
    out = {str(n)}
    if n >= 1000 and n % 1000 == 0:
        out.add(str(n // 1000))
    if n >= 1_000_000 and n % 100_000 == 0:
        out.add(f"{n / 1_000_000:g}".replace(".", ""))
    return out


def _normalize(raw: str) -> str:
    if ":" in raw:
        return raw.lstrip("0") or "0"
    # Thousands separators only: 420,000 / 420.000 -> 420000
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw):
        return re.sub(r"[.,]", "", raw)
    return raw.replace(",", "").replace(".", "")


def _walk(value: Any) -> Iterable[Any]:
    if isinstance(value, dict):
        for v in value.values():
            yield from _walk(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            yield from _walk(v)
    else:
        yield value

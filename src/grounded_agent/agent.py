"""The pipeline: understand -> decide (code) -> respond -> guardrail."""

from __future__ import annotations

from .catalog import load_catalog
from .guardrail import check
from .models import AgentResult, Property
from .respond import Responder, TemplateResponder
from .rules import decide
from .understand import Understander

MAX_ATTEMPTS = 2


class GroundedAgent:
    def __init__(
        self,
        understander: Understander,
        responder: Responder,
        catalog: dict[str, Property] | None = None,
    ) -> None:
        self.understander = understander
        self.responder = responder
        self.catalog = catalog if catalog is not None else load_catalog()
        self.safe_responder = TemplateResponder()

    def handle(self, message: str) -> AgentResult:
        intent = self.understander.understand(message)
        decision = decide(intent, self.catalog)

        blocked: list[str] = []
        feedback: str | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            draft = self.responder.respond(message, decision, feedback)
            report = check(draft, decision.facts, message)
            if report.ok:
                return AgentResult(intent, decision, draft, report, attempt, blocked)
            blocked.append(draft)
            feedback = (
                "Your reply mentioned values that are not in the facts: "
                + ", ".join(report.ungrounded_numbers + report.ungrounded_codes)
                + ". Rewrite it using only the facts."
            )

        # Two blocked drafts: send the deterministic template instead of guessing again.
        safe = self.safe_responder.respond(message, decision)
        return AgentResult(intent, decision, safe, check(safe, decision.facts, message), MAX_ATTEMPTS + 1, blocked)

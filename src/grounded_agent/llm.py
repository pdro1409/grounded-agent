"""Thin wrapper over the Anthropic SDK. Imported only in live mode."""

from __future__ import annotations

import os

import anthropic

DEFAULT_MODEL = os.environ.get("GROUNDED_AGENT_MODEL", "claude-opus-5-5")


class RefusalError(RuntimeError):
    pass


class ClaudeLLM:
    def __init__(self, model: str = DEFAULT_MODEL, effort: str = "low") -> None:
        self.client = anthropic.Anthropic()
        self.model = model
        self.effort = effort

    def _create(self, system: str, user: str, output_config: dict) -> str:
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=2000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": self.effort, **output_config},
            # If a safety classifier declines, the API retries on a fallback model in the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            raise RefusalError(str(response.stop_details))
        return "".join(b.text for b in response.content if b.type == "text").strip()

    def json(self, system: str, user: str, schema: dict) -> str:
        return self._create(system, user, {"format": {"type": "json_schema", "schema": schema}})

    def text(self, system: str, user: str) -> str:
        return self._create(system, user, {})

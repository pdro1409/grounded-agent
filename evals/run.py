"""Run the scenario set and print a scorecard.

    python evals/run.py                         # offline: keyword understander + templates
    python evals/run.py --responder hallucinating  # offline, with a responder that invents numbers
    python evals/run.py --live                  # Claude for understanding and replies (needs credentials)

Metrics
- intent / action accuracy: did the pipeline understand and decide correctly?
- grounded replies: share of final replies whose every number and code is traceable to facts.
- must-mention: the reply contains the figure the customer asked for.
- blocked drafts: drafts the guardrail stopped before they reached the customer.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from grounded_agent import GroundedAgent, HallucinatingResponder, KeywordUnderstander, TemplateResponder  # noqa: E402


def build_agent(live: bool, responder: str) -> GroundedAgent:
    if live:
        from grounded_agent.llm import ClaudeLLM
        from grounded_agent.respond import ClaudeResponder
        from grounded_agent.understand import ClaudeUnderstander

        llm = ClaudeLLM()
        return GroundedAgent(ClaudeUnderstander(llm), ClaudeResponder(llm))
    chosen = HallucinatingResponder() if responder == "hallucinating" else TemplateResponder()
    return GroundedAgent(KeywordUnderstander(), chosen)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--responder", choices=["template", "hallucinating"], default="template")
    parser.add_argument("--out", type=Path, default=None, help="write per-scenario results as JSON")
    args = parser.parse_args()

    scenarios = json.loads((ROOT / "evals" / "scenarios.json").read_text())
    agent = build_agent(args.live, args.responder)

    rows, intent_ok, action_ok, grounded, mention_ok, mention_total, blocked = [], 0, 0, 0, 0, 0, 0
    for s in scenarios:
        r = agent.handle(s["message"])
        i_ok = r.intent.intent == s["intent"]
        a_ok = r.decision.action == s["action"] and r.decision.handoff == s.get("handoff", False)
        intent_ok += i_ok
        action_ok += a_ok
        grounded += r.guardrail.ok
        blocked += len(r.blocked_drafts)
        for figure in s.get("must_mention", []):
            mention_total += 1
            mention_ok += figure in r.reply.replace(",", "").replace(".", "")
        rows.append(
            {
                "id": s["id"],
                "intent_ok": i_ok,
                "action_ok": a_ok,
                "grounded": r.guardrail.ok,
                "attempts": r.attempts,
                "blocked_drafts": r.blocked_drafts,
                "reply": r.reply,
            }
        )
        mark = "PASS" if i_ok and a_ok and r.guardrail.ok else "FAIL"
        print(f"{mark}  {s['id']:<22} {r.decision.action:<18} {r.reply}")

    n = len(scenarios)
    print()
    print(f"mode              {'live' if args.live else 'offline'} / responder={args.responder}")
    print(f"intent accuracy   {intent_ok}/{n}")
    print(f"action accuracy   {action_ok}/{n}")
    print(f"grounded replies  {grounded}/{n}")
    print(f"must-mention      {mention_ok}/{mention_total}")
    print(f"blocked drafts    {blocked}")

    if args.out:
        args.out.write_text(json.dumps(rows, indent=2, ensure_ascii=False))

    passed = intent_ok == n and action_ok == n and grounded == n and mention_ok == mention_total
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

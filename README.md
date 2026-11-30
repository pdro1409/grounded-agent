# grounded-agent

**An LLM customer-service agent that can't send a number it can't trace back to the database.**

Making an LLM chat with customers is easy. Making it stop inventing prices, fees and
availability is the actual job. This repo is a small, runnable version of the pattern I
use in production for real estate agencies on WhatsApp: the model understands and
writes, plain code decides, and a deterministic guardrail blocks any reply that mentions
a figure nobody can trace back.

```
customer message
      │
      ▼
┌──────────────┐   structured output (JSON schema)
│ 1. Understand│── intent, property code, filters, preferred slot
│    (LLM)     │   the model decides nothing here
└──────┬───────┘
       ▼
┌──────────────┐   plain Python, unit tested
│ 2. Decide    │── search, answer, book, ask, hand off
│    (code)    │   missing data is never guessed: it becomes a hand-off
└──────┬───────┘
       ▼ facts
┌──────────────┐
│ 3. Respond   │── writes the reply using only the facts
│    (LLM)     │
└──────┬───────┘
       ▼ draft
┌──────────────┐   every number and property code in the draft must appear in
│ 4. Guardrail │── the facts or in the customer's own message
│    (code)    │   blocked → retry once with feedback → deterministic template
└──────┬───────┘
       ▼
    reply
```

## Why it's built this way

- **Business rules live in code, not in the prompt.** Whether a property accepts financing
  or a slot is free is a database lookup, not something to ask a model. The rules are
  ordinary functions with ordinary tests.
- **The model only sees the facts it may use.** The responder gets the rules' output, not
  the catalog, so there is nothing else to pull numbers from.
- **The guardrail is dumb on purpose.** It doesn't ask another model whether the reply
  "looks right". It extracts every number and property code and refuses any it can't find
  in the facts, accepting the formats people actually write (`$420,000`, `420.000`, `420k`,
  `09:00` vs `9:00`).
- **Unknown means hand-off.** `accepts_financing: null` produces "I'll confirm with an
  agent", never a guess.
- **Evals run on every change.** A scenario set checks intent, decision and grounding.
  An offline mode makes the whole pipeline deterministic so it runs in CI with no API key.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

pytest                                          # unit tests
python evals/run.py                             # offline evals
python evals/run.py --responder hallucinating   # a responder that invents numbers on purpose
```

Live mode uses Claude for understanding and replies (`claude-opus-5-5` by default,
override with `GROUNDED_AGENT_MODEL`):

```bash
pip install -e ".[live]"
export ANTHROPIC_API_KEY=...
python evals/run.py --live --out results.json
```

## Offline eval results

Offline mode swaps the two LLM stages for deterministic stand-ins (a keyword classifier
and reply templates), so these numbers test the rules and the guardrail, not a model.

| Mode | Intent | Decision | Grounded replies | Blocked drafts |
|---|---|---|---|---|
| templates | 16/16 | 16/16 | 16/16 | 0 |
| hallucinating responder | 16/16 | 16/16 | 16/16 | 16 |

The second row is the point: the hallucinating responder adds an invented tax figure and
a walking time to every first draft. All 16 were blocked, the retry came back clean, and
no customer would have seen them.

## Layout

```
src/grounded_agent/
  understand.py   stage 1: Claude with a JSON schema, or the keyword stand-in
  rules.py        stage 2: search, answers, booking, hand-off
  respond.py      stage 3: Claude, templates, and the hallucinating test double
  guardrail.py    stage 4: number and code grounding check
  agent.py        the pipeline and the retry/fallback policy
  llm.py          thin wrapper over the Anthropic SDK (live mode only)
data/properties.json   fake catalog
evals/                 scenarios and runner
tests/                 unit tests
```

All data in this repo is fictional.

## License

MIT

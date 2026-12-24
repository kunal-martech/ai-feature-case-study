# Case study: shipping an LLM feature in a marketing product

**Feature:** an AI client-report writer. It turns one month of Google Search Console and GA4 numbers into a client-ready narrative for agencies. The AI drafts; an account manager reviews and approves.

**Author:** Kunal Yadav ([kunal-martech](https://github.com/kunal-martech)). **Status:** product plan, December 2026. Nothing here has been built or launched. Every target and estimate is labelled as an assumption, and there are no invented interviews or results.

## Starting point

[search-report-explainer](https://github.com/kunal-martech/search-report-explainer) is my rule-based tool. It compares two Search Console exports and writes a templated plain-English summary. Its numbers are covered by 51 automated tests, but the prose is generic, and it reads Search Console only. This case study plans the AI layer on top of it.

## Core design choices

1. **The model never writes numbers.** The rule engine computes a facts table. The model writes prose with placeholders like `{{F12}}`, and code inserts the values. A validator then blocks any stray digit (digits are allowed only in verbatim quoted user text and fixed-format dates), unknown fact ID, or "rose" written against a falling number.
2. **No invented causes.** The model may give a cause only if the agency's own notes state it. Anything else is phrased as "possible factors to check".
3. **A person approves every report.** Nothing is auto-sent in v1. Each sentence links to its source facts, which makes review fast.
4. **Cheap model by default, and eval-gated.** Claude Sonnet 5.5 drafts. Claude Haiku 5.5 screens tone. Claude Opus 5.5 judges offline evals through the Batch API. Opus drafts only if evals show the gain is worth about twice the cost.

## Key numbers (assumptions, from [the cost model](model/cost_model.py))

| | Value |
|---|---|
| **Headline:** AI cost per approved report, Sonnet 5.5, fully loaded, no caching, no batch | about $0.07 ($0.0682) |
| Upside: with warm prompt caching | about $0.05 |
| Upside: with month-end Batch API | about $0.04 |
| Upside: batch and caching together | about $0.03 |
| Stress case (Opus 5.5, no cache, 3 drafts, heavy thinking) | about $0.42 |
| Assumed review time saved per report (assumption, not measured; sensitivity at 2 to 20 min in unit economics) | 25 min (40 min to write by hand vs 15 min to review) |
| Review time that pays for the model | about 0.6 min per report |

So the real cost is review time, not tokens.

## Documents

| Doc | What it covers |
|---|---|
| [PRD](docs/prd.md) | Problem, why now and alternatives considered, users, goals, user stories, requirements and acceptance criteria, review UX, failure modes, launch plan |
| [Evals](docs/evals.md) | Golden dataset, deterministic number checks, LLM-judge rubric, human sampling, pass bars, offline vs online |
| [Guardrails](docs/guardrails.md) | Grounding, uncertainty language, prompt injection from page titles and queries, PII, data retention |
| [Unit economics](docs/unit-economics.md) | Cost per report by model, caching and batch maths, margin scenarios, latency |
| [Metrics](docs/metrics.md) | North star, input and guardrail metrics, event spec |
| [Decision log](docs/decision-log.md) | Six decisions, each with its options and trade-offs |

Top trade-offs at a glance: [docs/decisions.md](docs/decisions.md).

Run the cost model with `python3 model/cost_model.py` (Python 3, no dependencies).

## Licence

Text and documents: [CC BY 4.0](LICENSE). Copyright 2026 Kunal Yadav.

# Decision log

Author: Kunal Yadav. Format: lightweight ADRs. All decisions have status **Proposed**, dated December 2026. None has been validated with production data; "revisit when" states what would change the decision.

Related: [prd.md](./prd.md), [metrics.md](./metrics.md), [evals.md](./evals.md), [guardrails.md](./guardrails.md), [unit-economics.md](./unit-economics.md), [../model/cost_model.py](../model/cost_model.py).

Cost figures (USD per approved report) come from `model/cost_model.py`. All token counts in it are assumptions (6,000 static prefix tokens, 4,200 per-client input tokens, 1,000 visible plus 1,500 thinking output tokens, 1.43 drafts per approved report = 1 / 70% first-pass pass rate). Prices are in USD per million tokens. Its price table was taken from the Claude API reference available to the author in November 2026 and should be re-checked against Anthropic's published pricing before any real budgeting.

---

## D1. Model choice and tiering

Status: Proposed. Date: December 2026.

**Context.** The model writes prose around placeholders; it does not compute or write numbers ([D2](#d2-deterministic-numbers-via-placeholders)). The task is bounded: summarise structured facts in a given voice. Review time, not tokens, dominates cost.

**Options.**

| Option | Cost per approved report (USD, Assumption) none / cached / batch+cache |
|---|---|
| Claude Opus 5.5 (`claude-opus-5-5`) | 0.130 / 0.097 / 0.049 |
| Claude Sonnet 5.5 (`claude-sonnet-5-5`) | 0.065 / 0.049 / 0.024 |
| Claude Haiku 5.5 (`claude-haiku-5-5`) | 0.0032 / 0.0025 / 0.0012 |

**Decision.**

- Draft with Sonnet 5.5 at low or medium effort as the default.
- Use Haiku 5.5 for cheap classification checks (tone and banned-claim screen), not for drafting.
- Consider Opus 5.5 for drafting only if the offline eval shows a quality gain that matters (for example fewer unsupported causal claims or fewer major edits). Opus is about twice the cost for the same token assumptions, and the quality gain is unproven.
- Use Opus 5.5 as the offline LLM judge, run through Message Batches ([D5](#d5-month-end-batch-api-vs-synchronous-generation)). Judge scores are calibrated against human labels ([evals.md](./evals.md)).

**Trade-offs.** Sonnet may write slightly flatter prose than Opus; Haiku checks may miss subtle tone issues. In exchange, cost per report stays at cents and the system does not depend on the most expensive tier. Tiers are separate configuration, so changing one does not touch the validator.

**Revisit when.** Eval shows Opus drafts reduce major-edit rate or unsupported causal claims by a margin we set in advance ([evals.md](./evals.md)); prices or model versions change; Haiku screen precision falls below its eval bar.

---

## D2. Deterministic numbers via placeholders

Status: Proposed. Date: December 2026.

**Context.** A wrong figure in a client report is the highest-severity failure. Account managers need to trust every number without rechecking it.

**Options.**

1. Model writes numbers; a checker compares them to the facts after the fact.
2. Model writes prose with `{{Fn}}` placeholders; a renderer inserts formatted values; a validator rejects stray digits, unknown IDs and direction words that contradict the sign.

**Decision.** Option 2. The engine produces a facts table (IDs, value, unit, period, source); the model never writes digits. Digits are allowed only inside verbatim quoted user text (analyst notes, queries, URLs) and fixed-format dates; there is no numeric allow-list ([evals.md](./evals.md), section 2).

**Trade-offs.**

- Gain: numeric errors are prevented by construction rather than caught probabilistically. Hover links from sentence to fact are straightforward.
- Cost: prose can read slightly stilted when it cannot compute ("about double"); comparisons and rankings must be precomputed as facts, so the engine needs richer outputs; the quoted-text and date rules need maintenance; the model may misuse a placeholder (right number, wrong meaning), which the validator only partly catches (direction checks) and the eval and human review cover.
- Option 1 would be more fluent but leaves a residual error rate that cannot be driven to zero, and parsing numbers from free text (formats, rounding, locales) is itself error-prone.

**Revisit when.** Placeholder misuse (right ID, wrong meaning) is found in sampled review more than occasionally; account managers report that the text is too stilted; the engine cannot supply a needed derived fact without large effort.

---

## D3. Human approval always vs auto-send for trusted workspaces

Status: Proposed. Date: December 2026.

**Context.** The report goes to a client under the agency's name. The account manager owns the relationship and the causes behind the numbers.

**Options.**

1. Every report needs a human approver (v1 behaviour).
2. Auto-send for workspaces with a clean track record.
3. Auto-send only for reports that pass all checks and have a low edit history.

**Decision.** Option 1 in v1 with no auto-send path. The edit diff is logged and feeds the metrics ([metrics.md](./metrics.md)). Self-approval is allowed as a workspace setting where the account manager is also the lead, but the validator gate applies.

**Trade-offs.** Review time stays in the process, which caps the time saved. In exchange, there is a named accountable person for every report, no silent failure, and an audit trail. Auto-send would save more time but a single wrong claim would damage trust in the whole feature, and we have no data on error rates yet.

**Revisit when.** After GA, a sustained period meets the guardrail targets (zero numeric errors, post-send issue rate and unsupported-causal-claim rate within target) and agencies ask for it. Even then, we would start with a delayed-send preview rather than fully silent sending.

---

## D4. Causal claims only from analyst notes

Status: Proposed. Date: December 2026.

**Context.** Search Console and GA4 data show what changed, not why. A model can easily produce plausible but unsupported reasons ("because of the algorithm update"). A client acting on a wrong cause is a real harm.

**Options.**

1. Let the model infer causes from the data.
2. Allow a cause only if it appears in analyst notes (what the agency did) or a known data caveat; otherwise use hedged language and list "possible factors to check" as questions.
3. Never discuss causes.

**Decision.** Option 2. Cause sentences link to the source note or caveat. Without a source, the draft uses hedged wording and presents questions. Hedged sentences are flagged for the reviewer ([prd.md](./prd.md), section 6). The rate of unsupported causes is a guardrail metric and an eval target ([metrics.md](./metrics.md), [evals.md](./evals.md), [guardrails.md](./guardrails.md)).

**Trade-offs.** Drafts can look less insightful when notes are missing; the quality of the drivers section depends on account managers writing notes. Gain: no invented explanations. Option 1 is more impressive in a demo and riskier in practice; option 3 removes the most useful part of the report.

**Revisit when.** Account managers consistently skip notes (we would then redesign capture, not loosen the rule); evals show a reliable way to propose causes labelled clearly as hypotheses with evidence from the data.

---

## D5. Month-end Batch API vs synchronous generation

Status: Proposed. Date: December 2026.

**Context.** Reports are due on a monthly cycle, so many drafts are needed at once and few of them are urgent in seconds. Interactive actions (regenerate a section) are latency-sensitive.

**Options.**

1. All synchronous.
2. Month-end bulk generation through Message Batches; interactive regenerate through the synchronous API.

**Decision.** Option 2. Batches cost 50% of standard prices ([Batch processing docs](https://platform.claude.com/docs/en/build-with-claude/batch-processing)); the discount stacks with prompt caching. Most batches finish within 1 hour, but 24 hours is an expiry, not a service level, so the product must not promise a delivery time. Failed or expired items fall back to synchronous generation. Prompt caching applies to the static prefix of about 6,000 tokens with a 5-minute TTL, and cache hits inside a batch are best-effort, so the batch-plus-cache figure is a lower bound; the headline stays the no-cache, non-batch figure (about 0.065 for the draft alone, 0.068 fully loaded), with batch-only (about 0.032) as an upside; see [unit-economics.md](./unit-economics.md).

**Trade-offs.** Cost per approved report with Sonnet 5.5 drops from about 0.049 (cached) to about 0.024 (batch plus cache), a saving of about 2.5 US cents per report; against the no-cache headline of 0.065 the saving is about 4 cents. Against that: more moving parts (batch tracking, fallback, status UI), and drafts may not be ready when the account manager starts. Because the dollar saving per report is small, this is the first decision to drop if it slows delivery.

**Revisit when.** Beta shows account managers start reviewing before drafts return; batch completion falls below the target in [metrics.md](./metrics.md); volume is too small for the saving to matter.

---

## D6. Build on the baseline rule engine vs raw CSVs to the model

Status: Proposed. Date: December 2026.

**Context.** The owner's existing tool, [search-report-explainer](https://github.com/kunal-martech/search-report-explainer), already parses Search Console exports and computes totals, movers, new and lost items, near-page-one queries and caveats, with 51 automated tests, in the browser.

**Options.**

1. Send raw CSVs to the model and ask it to analyse them.
2. Reuse and extend the deterministic engine to produce a facts table; send only the facts (and permitted text fields) to the model.

**Decision.** Option 2. The engine stays the source of truth for every number. It is extended with GA4 organic landing-page facts and fact IDs.

**Trade-offs.**

- Gain: reproducible numbers, unit-testable, smaller prompts (the 4,200-token per-client input assumes a facts table of about 3,500 tokens), less data exposed to the model, and a natural fit for placeholders ([D2](#d2-deterministic-numbers-via-placeholders)).
- Cost: the engine limits what the model can notice; anything not computed is not mentioned. The baseline's expected-CTR curve is illustrative, not Google data, so the facts derived from it must be labelled as estimates. The baseline runs in a browser with no server; the product version needs a server-side port or a shared module, which is engineering work. Raw-CSV prompts would be faster to prototype, but give no guarantee that totals are right and send far more tokens and data.

**Revisit when.** Evals show frequent missed material changes that the engine could not have surfaced (add a fact type, not raw data); a new data source arrives that is awkward to precompute.

# Unit economics: cost per client report

Status: planning estimate, December 2026. No production traffic exists, so **every token count, time and price below is an assumption** unless a source is given. The maths is reproducible: `python3 model/cost_model.py` ([model/cost_model.py](../model/cost_model.py)).

**Summary.** The conservative headline is **about 7 US cents per approved report** on Claude Sonnet 5.5, fully loaded, with no prompt caching and no Batch API (USD 0.0682). Caching and batch are upside scenarios: about 5 cents with a warm cache, about 4 cents in a month-end batch, about 3 cents with both. Even a stress case on Opus 5.5 stays under 45 cents. Model spend is not what makes or breaks this feature. The account manager's review time is: one minute of review costs more than the whole model bill. So the product is designed to cut review minutes (sentence-to-fact links, deterministic number checks), not tokens.

## 1. Prices used

Anthropic first-party API list prices, in **USD per million tokens** (MTok; every price in this document is USD per million tokens unless stated). They come from the Claude API reference in the `claude-api` skill, with the model table cached 2026-11-03. The live page is the [Anthropic pricing page](https://platform.claude.com/docs/en/about-claude/pricing). Re-check it before budgeting.

| Model | Model ID | Input (USD per million tokens) | Output (USD per million tokens) | Cache read (USD per million tokens) | Cache write, 5-min TTL (USD per million tokens) |
|---|---|---:|---:|---:|---:|
| Claude Opus 5.5 | `claude-opus-5-5` | 4.00 | 20.00 | 0.20 | 5.00 |
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | 2.00 | 10.00 | 0.10 | 2.50 |
| Claude Haiku 5.5 | `claude-haiku-5-5` | 0.10 | 0.50 | 0.01 (assumed) | 0.125 |

Notes:
- Cache writes cost 1.25x the input price for the 5-minute TTL and 2x for the 1-hour TTL. Cache reads are 0.05x the input price on Opus 5.5 and Sonnet 5.5. The source does not state Haiku 5.5's cache-read price, so it is assumed at the generic 0.1x rate. That changes Haiku costs by fractions of a cent.
- Haiku 5.5 prices apply to prompts of 100K tokens or fewer (above that, USD 0.50 input / 2.50 output per million tokens; per the pricing page above). Our prompts are about 10K tokens.
- The [Batch API](https://platform.claude.com/docs/en/build-with-claude/batch-processing) gives 50% off every token, cache reads and writes included. Batches that are not finished within 24 hours expire; most finish within 1 hour.
- Thinking tokens are billed as output. Thinking cannot be switched off on Opus 5.5 (per Anthropic API docs as of Dec 2026), so effort is the control. The model therefore assumes some thinking on every draft.
- Assumption: Haiku 5.5 may tokenize the same text differently from Sonnet, so its token counts should be re-measured with the token-counting endpoint.

## 2. Token assumptions per draft

| Component | Tokens | Cacheable? | Basis (assumption) |
|---|---:|---|---|
| Static prefix: system prompt, style guide, rules, 2 synthetic worked examples | 6,000 | Yes, identical for every client | Rough size of a detailed prompt with two ~1,200-token examples |
| Per-client input: facts table JSON (totals, top 20 movers per list, GA4 landing pages) | 3,500 | No | About 60 facts at about 50 tokens each, plus headers |
| Analyst notes ("what we did this month") | 300 | No | A short paragraph |
| Client voice profile (tone, banned words) | 400 | No | Stored per client |
| **Input total** | **10,200** | 6,000 cacheable | |
| Visible output: about 700-word narrative with `{{F12}}` placeholders | 1,000 | n/a | About 1.4 tokens per word |
| Thinking output at low/medium effort | 1,500 | n/a | Assumption; see the sensitivity check in section 5 |
| **Output total** | **2,500** | | |
| Drafts per approved report (first draft plus retries and regenerations) | 1.43 | | Derived: 1 / 0.70, where 70% is the first-pass pass-rate bar in [evals.md](./evals.md) section 5. Tracked as `draft_count` in [metrics.md](./metrics.md) |

The static prefix is above the 512-token minimum cacheable length (per Anthropic API docs as of Dec 2026), so caching applies.

## 3. The maths (one draft, Sonnet 5.5, no discounts)

```
prefix   6,000 x $2.00 / 1M  = $0.0120
client   4,200 x $2.00 / 1M  = $0.0084
output   2,500 x $10.00 / 1M = $0.0250
                       total = $0.0454 per draft
x 1.43 drafts per approved report (1 / 0.70) = $0.0649
```

The no-cache, non-batch figure ($0.0649 for the draft alone) is the conservative planning number. Upside scenarios, not the base case: with a warm cache the prefix is billed at the cache-read rate, 6,000 x $0.10 / 1M = $0.0006 instead of $0.0120, so a draft costs $0.0340 and **$0.0486 per approved report**. The Batch API halves the uncached figure to **$0.0324** and the cached figure to **$0.0243**.

Output is 55% of the uncached cost and about 74% of the cached cost. So the levers that matter most are shorter thinking (effort) and fewer regenerations, not shorter prompts.

### Cost per approved report (USD, 1.43 drafts; "No discount" is the headline)

| Model | No discount | Prompt caching | Batch | Batch + caching |
|---|---:|---:|---:|---:|
| Opus 5.5 | 0.1297 | 0.0971 | 0.0649 | 0.0486 |
| **Sonnet 5.5 (default)** | **0.0649** | 0.0486 | 0.0324 | 0.0243 |
| Haiku 5.5 | 0.0032 | 0.0025 | 0.0016 | 0.0012 |

How caching behaves in practice:
- **Interactive regenerate.** The cache lives 5 minutes from the start of the last request that used it, and every hit refreshes it. An account manager who regenerates within 5 minutes gets the cached rate. Writing a cache entry costs 1.25x, so two requests break even (1.25x + 0.05x on Sonnet 5.5, against 2x uncached).
- **Month-end batch.** Cache hits inside a batch are best-effort, not guaranteed. The "Batch + caching" column is therefore a lower bound, and the "No discount" column stays the headline.
- **Cache write cost per run.** One write of the prefix costs 6,000 x $2.50 / 1M = $0.015 on Sonnet 5.5. Spread over a run of 40 reports, that is negligible.

### Month-end run, 40 client reports (an assumed mid-size agency)

| Model | No discount | Caching | Batch | Batch + caching |
|---|---:|---:|---:|---:|
| Opus 5.5 | $5.19 | $3.92 | $2.59 | $1.96 |
| Sonnet 5.5 | $2.59 | $1.96 | $1.30 | $0.98 |
| Haiku 5.5 | $0.13 | $0.10 | $0.065 | $0.05 |

## 4. Fully loaded AI cost per approved report

The draft is not the only model call:

| Item | Assumption | Headline: sync, no cache | Upside: warm cache | Upside: batch | Upside: batch + cache |
|---|---|---:|---:|---:|---:|
| Drafting | See above | $0.0649 | $0.0486 | $0.0324 | $0.0243 |
| Haiku 5.5 tone and banned-claim screen | 1,200 input + 300 output tokens per draft, 1.43 drafts | $0.0004 | $0.0004 | $0.0004 | $0.0004 |
| Opus 5.5 LLM judge (not a human review) on a 10% online sample, via Batches | 7,200 input + 1,500 output tokens, 50% off, times 0.10 | $0.0029 | $0.0029 | $0.0029 | $0.0029 |
| **Total** | | **$0.0682** | $0.0519 | $0.0358 | $0.0276 |

The deterministic validator and renderer run in our own code and have no per-token cost.

**Offline evaluation run** (see [evals.md](./evals.md)): 60 golden cases, one Sonnet 5.5 draft each via Batches ($1.36), plus an Opus 5.5 judge via Batches ($1.76), comes to **about $3.13 per full regression run**. Running it on every prompt or model change is affordable. Human rating time costs far more than this.

## 5. Sensitivity

| Change | Draft cost per approved report (no cache, no batch) | vs base |
|---|---:|---:|
| Base case (Sonnet 5.5) | $0.065 | 1.0x |
| Thinking 1,500 -> 4,000 tokens (higher effort) | $0.101 | 1.6x |
| Stress case: Opus 5.5, no cache, 4,000 thinking tokens, 3 drafts | $0.422 | 6.5x |

Stress-case arithmetic (USD per million tokens: 4 input, 20 output): (6,000 x 4 + 4,200 x 4 + 5,000 x 20) / 1M = $0.1408 per draft, x 3 = $0.4224.

## 6. Labour: the cost that matters

| Assumption (to validate in discovery, see [prd.md](./prd.md)) | Value |
|---|---:|
| Time to write a monthly narrative by hand from the numbers | 40 min |
| Time to review and edit an AI draft that has fact links | 15 min |
| Account-manager loaded cost | ₹600/hour (about $7/hour at an assumed ₹85 per USD) |

- Labour cost per report falls from ₹400 to ₹150, a saving of **₹250 (about $2.94)**. **This is an assumption**, not a measurement: it rests on the 40 and 15 minute figures above, which discovery must replace.
- Model cost is about **₹5.8** (fully loaded, headline: $0.0682). That is roughly 2% of the assumed saving.
- **Break-even:** the feature pays for itself if it saves about **0.6 minutes** of review per report: $0.0682 / ($7.06 / 60 min) = 0.58 min.

**Sensitivity to minutes saved per report** (assumption: ₹600/hour = $7.06/hour; AI cost is the headline $0.0682):

| Minutes saved | Value of time saved | AI cost as share of value | Net per report |
|---:|---:|---:|---:|
| 2 | $0.24 | 29.0% | $0.17 |
| 5 | $0.59 | 11.6% | $0.52 |
| 10 | $1.18 | 5.8% | $1.11 |
| 20 | $2.35 | 2.9% | $2.28 |
| 25 (base assumption) | $2.94 | 2.3% | $2.87 |

The feature stays net positive on model cost even at 2 minutes saved; whether it is worth building depends on the other costs (review risk, engineering, support), which this study does not estimate.
- **Risk:** if checking an AI draft takes as long as writing one, the feature saves nothing, however cheap the tokens. Time-to-approve is therefore an input metric, and a launch gate (median at most 15 minutes) in [metrics.md](./metrics.md).

## 7. Price and margin scenarios

Illustrative pricing for an add-on charged per client workspace per month (one report each). AI gross margin = (price - AI cost) / price. It excludes hosting, support and payment fees, which this study does not estimate.

| Price per report per month | AI cost: headline (Sonnet sync, no cache, $0.068) | Margin | AI cost: stress ($0.42) | Margin |
|---:|---:|---:|---:|---:|
| $1 | $0.068 | 93.2% | $0.42 | 58% |
| $3 | $0.068 | 97.7% | $0.42 | 86% |
| $5 | $0.068 | 98.6% | $0.42 | 92% |

Reading: model cost allows almost any price above $1. The price should follow the value of the saved time (about $2.94 per report on the assumptions above), not the token cost. A $3 add-on asks the agency to pay about the value of one report's saved time. That only works if measured time savings beat the 40 vs 15 minute assumption, so the price stays a hypothesis until beta data exists.

## 8. Latency

This study uses no published throughput figure; latency must be measured in dogfood. Working model:

```
latency ≈ time to first token + (output tokens, thinking included) / output speed
```

- **Illustration only.** At an assumed 60 output tokens/second, 2,500 output tokens take about 42 seconds, plus time to first token.
- **Targets (proposed).** Interactive draft: p95 under 60 s, streamed section by section so the reviewer can start reading at once. Single-section regenerate: p95 under 20 s.
- **Month-end batch.** Not latency-sensitive. Most batches finish within 1 hour, but 24 hours is the expiry, not a service-level agreement. Run the batch overnight on the 1st of the month, and fall back to synchronous drafts for any request that has not returned by the morning.
- **Latency levers, in order:** lower effort (less thinking), prompt caching (shorter time to first token on the cached prefix), and streaming. Fast mode on Opus 5.5 costs twice the standard price (per the pricing page above); it is not needed for a review-paced workflow.

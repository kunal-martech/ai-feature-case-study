# Metrics

Author: Kunal Yadav. Status: Proposed. Date: December 2026.

Related: [prd.md](./prd.md), [evals.md](./evals.md), [guardrails.md](./guardrails.md), [unit-economics.md](./unit-economics.md), [decision-log.md](./decision-log.md).

No product data exists. Every target below is a Target or Assumption to be revised after dogfood. None is a result.

## 1. North star

**Chosen: approved client reports per active workspace per month (AI-assisted).**

Definition: count of reports that reached "approved" status in a calendar month, where the approved text came from an AI draft, divided by the number of active workspaces that month. An active workspace has at least one client with data connected and at least one report started in the month.

Why this one:

- It only increments when a human approved a draft that passed the validator, so it already includes trust and quality. A bad draft is not counted.
- It is directly observable from events, with no survey or baseline needed.
- It reflects the behaviour that creates value: the agency chooses to run its monthly reporting through the tool.
- Month-end reporting is a fixed monthly cycle, so a monthly count matches the usage rhythm.

Weakness: it rewards volume, not savings. An agency with many clients scores higher regardless of benefit. Mitigation: read it alongside the input metrics below and normalise by clients where useful (approved reports divided by reports due).

**Alternative considered: account-manager minutes saved per approved report.**

- Closer to the real value (see [unit-economics.md](./unit-economics.md), where review time dominates cost).
- Hard to measure: needs a pre-tool baseline per account manager (from the time-and-motion discovery in [prd.md](./prd.md)) and an estimate of what writing would have taken. Time-to-approve measured in the tool counts only the time in the tool.
- Decision: track it as a secondary reported figure, estimated as `baseline minutes per report (from discovery) minus median time-to-approve`. It is an estimate and is labelled so. Revisit as the north star once the baseline is credible.

## 2. Metric definitions

Targets are labelled. "Event" names refer to the tracking spec in section 4.

### 2.1 Input metrics

| Metric | Definition | Formula | Data source | How measured | Target |
|---|---|---|---|---|---|
| Draft generation rate | Share of due client-months for which a draft was generated | `client-months with draft_generated / client-months due` (due = client with data connected for the month) | `report_due` (derived), `draft_generated` | Weekly count per workspace | Target: 80% in beta (Assumption: low adoption early is expected) |
| Approve-without-major-edit rate | Share of approved reports whose edit distance from the generated draft is below the major-edit threshold | `approved reports with ned < 0.30 / approved reports` (ned = normalised edit distance, section 3) | `report_approved` (carries `edit_distance_norm`) | Computed at approval | Target: 60% (Assumption: threshold 0.30 is a starting guess, calibrate against 20 or more real edits) |
| Time-to-approve | Time an account manager spends from first opening the draft to approval | Sum of active review time between `draft_opened` and `report_approved` (idle gaps over 5 minutes excluded) | `draft_opened`, `review_heartbeat`, `report_approved` | Median and p90 per workspace | **Launch gate:** median at most 15 minutes over at least 20 approved reports, at dogfood exit and GA entry (Assumption: the 15 minutes matches the review time in [unit-economics.md](./unit-economics.md); revisit after discovery measures the manual baseline) |
| Regenerate rate | Regenerations per approved report | `section_regenerated count / report_approved count` | `section_regenerated`, `report_approved` | Weekly | Target: at most 1.0 per report (Assumption). A very low value may mean people are not reading; a very high one means draft quality is poor. |
| Flag resolution rate | Flags raised that were resolved by editing vs acknowledged as is | `flags resolved by edit / flags raised` | `flag_raised`, `flag_resolved` | Weekly | Tracked, no target in v1 (diagnostic) |
| Drafts per approved report | Quality proxy that feeds cost | `draft_generated count / report_approved count` | same | Weekly | Assumption: 1.43 = 1 / 0.70 first-pass pass rate ([evals.md](./evals.md) section 5), as used in [unit-economics.md](./unit-economics.md) |

### 2.2 Guardrail metrics

| Metric | Definition | Formula | Data source | How measured | Target |
|---|---|---|---|---|---|
| Validator block rate | Share of generated drafts that fail validation on first pass | `drafts with validation_failed on first pass / drafts generated` | `validation_completed` | Daily | Target: under 10% after prompt tuning. A high rate wastes cost; a rate near 0 may mean the validator is too lax, so it is also checked with seeded bad drafts ([evals.md](./evals.md)). |
| Post-send correction or complaint rate | Share of approved reports later corrected or queried by the client for an error | `reports with post_send_issue / reports approved` | `post_send_issue` (logged manually by the account manager or lead) | Monthly | Target: 0 numeric errors; under 2% for any issue (Assumption). Any numeric error triggers the rollback rule in [prd.md](./prd.md). |
| Unsupported-causal-claim rate | Share of cause statements in sampled approved reports that are not backed by analyst notes or a data caveat | `unsupported cause sentences / cause sentences` in a sample | Sampled review by the agency lead or by us; offline eval gives the pre-launch estimate ([evals.md](./evals.md)) | 20% random spot-check by a second person after the pass bars are met (100% at launch), with at least 5 per workspace per month ([evals.md](./evals.md) section 4.2) | Target: 0% unsupported in sample (Assumption: strict on purpose) |
| Cost per approved report | Model cost per approved report | `sum(cost_usd across draft_generated and section_regenerated) / report_approved` | `draft_generated.cost_usd` (computed from token counts and the price table) | Monthly, per workspace | Assumption: Sonnet 5.5 about USD 0.065 for the draft without discounts (USD 0.068 fully loaded) per [unit-economics.md](./unit-economics.md); Target: under USD 0.15 |
| p95 latency (synchronous) | 95th percentile time for an interactive full draft, and separately for a single-section regenerate | percentile of `latency_ms` | `draft_generated`, `section_regenerated` where `mode = sync` | Daily | Target: full draft p95 under 60 s (streamed); section regenerate p95 under 20 s ([unit-economics.md](./unit-economics.md#8-latency)) |
| Batch completion | Share of month-end batch items returning a usable draft within the window | `batch items succeeded / batch items submitted` | `batch_item_completed` | Per batch | Target: 98% (Assumption); failures fall back to synchronous |

## 3. Edit-distance method

Purpose: measure how much the account manager changed the draft. It feeds approve-without-major-edit and is a quality signal.

1. Take the generated draft in its unrendered form (prose with `{{Fn}}` placeholders) and the approved text converted back to the same form, so that number formatting differences do not count as edits. Placeholders are single tokens.
2. Normalise both: Unicode NFC, lower-case, collapse whitespace, strip markdown markup.
3. Tokenise on whitespace and punctuation (word-level tokens, placeholders kept whole).
4. Compute word-level Levenshtein distance `d` (insertions, deletions, substitutions each cost 1).
5. Normalise: `ned = d / max(len(draft_tokens), len(approved_tokens))`, giving 0 (identical) to 1 (completely different).
6. Also compute per section so that a rewritten "likely drivers" section is visible.

Categories (Assumption, to calibrate on real edits): `ned < 0.10` minor, `0.10 to 0.30` moderate, `> 0.30` major.

Limits: a reorder counts as many edits; a pure style fix and a factual fix both count the same. To separate them, the review UI records an optional edit reason (factual, tone, structure, other). Edits that change a cause sentence are logged separately as `cause_edit`.

## 4. Event tracking spec

This is the single list of event names; [evals.md](./evals.md) uses these names and defines the failure types.

All events carry `workspace_id`, `user_id` (hashed), `client_id`, `report_id`, `period` (YYYY-MM), `ts`, `prompt_version`. Properties listed are additional. No report text or client data is stored in analytics events; text lives in the audit trail.

| Event | When | Properties |
|---|---|---|
| `report_due` | Month rolls and a client has data | `data_sources` (gsc, ga4), `has_analyst_notes` |
| `facts_built` | Engine produces facts table | `fact_count`, `caveat_count`, `engine_version`, `duration_ms` |
| `draft_generated` | Model draft returned | `mode` (sync, batch), `model`, `effort`, `input_tokens`, `cached_input_tokens`, `output_tokens`, `thinking_tokens`, `cost_usd`, `latency_ms`, `attempt` |
| `validation_completed` | Validator ran on a draft or edit | `passed`, `failure_types` (raw_digit, unknown_id, direction, missing_section, length, banned_word, guarantee, unsupported_cause, missing_must_mention, missing_caveat, pii_leak; the single list in [evals.md](./evals.md) section 2), `failure_count`, `trigger` (generation, edit) |
| `batch_submitted` | Month-end batch sent | `batch_id`, `item_count` |
| `batch_item_completed` | Batch item resolved | `batch_id`, `status` (succeeded, errored, expired), `fallback_used` |
| `draft_opened` | Account manager opens a draft | `draft_version` |
| `review_heartbeat` | Every 30 s while review screen is active | `active` (bool) |
| `fact_hovered` | Hover on a sentence's fact link | `section`, `fact_id` |
| `flag_raised` | A flag shown | `flag_type` (hedged_cause, low_confidence, caveat, no_fact_link), `section` |
| `flag_resolved` | Flag handled | `resolution` (edited, acknowledged), `flag_type` |
| `section_edited` | Inline edit saved | `section`, `edit_reason` (optional) |
| `section_regenerated` | Regenerate clicked | `section`, `model`, `cost_usd`, `latency_ms`, `mode` |
| `approve_blocked` | Approve attempted while disabled | `reason` (validator, open_flags) |
| `report_approved` | Approved | `approver_role`, `self_approved`, `edit_distance_norm`, `edit_distance_by_section`, `edit_category`, `time_to_approve_s`, `regenerate_count`, `flags_raised`, `flags_acknowledged`, `draft_count` |
| `report_exported` | Export or copy after approval | `format` |
| `post_send_issue` | Logged by user after the client replies | `issue_type` (numeric, cause, tone, omission, other), `severity` |
| `sample_review_completed` | Lead audits a sampled report | `cause_sentences`, `unsupported_cause_sentences`, `other_errors` |
| `ai_toggle_changed` | Workspace toggle | `enabled` |

## 5. Review cadence

- Daily during dogfood and beta: validator block rate, latency, batch completion.
- Weekly: input metrics, flag behaviour, cost per approved report.
- Monthly: north star, post-send issues, sampled causal-claim review (20% spot-check once pass bars are met; 100% before that).
- Targets are reset after dogfood using observed data, with the change recorded in [decision-log.md](./decision-log.md).

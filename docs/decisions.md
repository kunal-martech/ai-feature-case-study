# Top 5 trade-offs

A short summary. The full reasoning, options and "revisit when" triggers are in [decision-log.md](./decision-log.md). Nothing here is new. All decisions are Proposed and none has been validated with production data.

| # | Trade-off | What we gave up | What we got | Full entry |
|---|---|---|---|---|
| 1 | The model never writes numbers. It writes prose with placeholders. | Prose can read stilted. The engine must precompute comparisons. | Numeric errors are prevented, not caught after the fact. | [D2](./decision-log.md#d2-deterministic-numbers-via-placeholders) |
| 2 | A human approves every report. No auto-send. | Review time stays, which caps the time saved. | A named person is accountable. There is an audit trail. | [D3](./decision-log.md#d3-human-approval-always-vs-auto-send-for-trusted-workspaces) |
| 3 | Causes come only from analyst notes. | Drafts look less insightful when notes are missing. | No invented explanations. | [D4](./decision-log.md#d4-causal-claims-only-from-analyst-notes) |
| 4 | Build on the existing rule engine, not raw CSVs. | The model can only mention what the engine computes. A server-side port is needed. | Reproducible, testable numbers and smaller prompts. | [D6](./decision-log.md#d6-build-on-the-baseline-rule-engine-vs-raw-csvs-to-the-model) |
| 5 | Draft with Sonnet 5.5, not Opus 5.5. | Prose may be slightly flatter. | About half the cost per approved report, in the cost model's assumptions. | [D1](./decision-log.md#d1-model-choice-and-tiering) |

Left out: [D5](./decision-log.md#d5-month-end-batch-api-vs-synchronous-generation) (month-end batches). The saving is a few US cents per report. The log calls it the first decision to drop if it slows delivery.

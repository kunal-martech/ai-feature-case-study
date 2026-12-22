"""Cost-per-report model for the AI client-report writer.

Every token count below is an ASSUMPTION (no production traffic exists).
Prices: Anthropic first-party API list prices, USD per million tokens, from
https://platform.claude.com/docs/en/about-claude/pricing (opened December 2026).
Run: python3 model/cost_model.py

Unit: one "generation" = one full-draft equivalent.
"""

M = 1_000_000
RATE_USD_HR = 600 / 85   # ASSUMPTION: Rs 600/hour loaded cost at Rs 85 per USD

# name: (input, output, cache_read, cache_write_5m)
PRICES = {
    "Claude Opus 5.5 (claude-opus-5-5)": (4.00, 20.00, 0.20, 5.00),
    "Claude Sonnet 5.5 (claude-sonnet-5-5)": (2.00, 10.00, 0.10, 2.50),
    # Cache write (5-minute TTL) = 1.25x input; 1-hour TTL = 2x input.
    # Cache read: 0.05x input on Opus 5.5 and Sonnet 5.5; Haiku 5.5 is $0.01
    # per MTok on the pricing page (prompts up to 100,000 tokens).
    "Claude Haiku 5.5 (claude-haiku-5-5)": (0.10, 0.50, 0.01, 0.125),
}

# Token assumptions per generation (one draft of one client report)
STATIC_PREFIX = 6_000   # system prompt, style guide, 2 worked examples (cacheable)
CLIENT_INPUT = 4_200    # facts table JSON 3,500 + analyst notes 300 + client voice 400
VISIBLE_OUT = 1_000     # ~700-word narrative with fact placeholders
THINKING_OUT = 1_500    # thinking tokens, billed as output (assumption, effort low/medium)
# Generations per approved report: derived from the quality bar, not guessed.
# FIRST_PASS_RATE is the first-pass pass rate bar in docs/evals.md section 5 (Target 70%):
# share of drafts that pass the validator and are approved without a full regeneration.
# Expected drafts per approved report = 1 / pass rate (geometric retries). Section
# regenerates and validator retries are counted as full-draft equivalents (conservative).
FIRST_PASS_RATE = 0.70
GENERATIONS = 1 / FIRST_PASS_RATE   # 1.43


def cost_one_generation(p, cached):
    inp, out, c_read, _ = p
    prefix_rate = c_read if cached else inp
    return (STATIC_PREFIX * prefix_rate + CLIENT_INPUT * inp
            + (VISIBLE_OUT + THINKING_OUT) * out) / M


def cost_per_report(p, mode):
    """mode: 'none' | 'cache' | 'batch' | 'batch+cache'.
    'cache' assumes the prefix is already warm (one write is amortised over
    many reports in a month-end run); the write premium is added once per
    run below in run_cost()."""
    cached = "cache" in mode
    c = cost_one_generation(p, cached) * GENERATIONS
    if "batch" in mode:
        c *= 0.5  # 50% off every token, cache reads/writes included
    return c


def run_cost(p, mode, reports, ttl_1h=False):
    """Total cost of a month-end run of `reports` reports, incl. one cache write.
    ttl_1h: write the prefix with the 1-hour TTL (2x input) instead of 5 minutes."""
    base = cost_per_report(p, mode) * reports
    if "cache" in mode:
        write = STATIC_PREFIX * (2 * p[0] if ttl_1h else p[3]) / M
        base += write * (0.5 if "batch" in mode else 1)
    return base


if __name__ == "__main__":
    modes = ["none", "cache", "batch", "batch+cache"]
    print(f"Tokens per generation: prefix {STATIC_PREFIX}, client {CLIENT_INPUT}, "
          f"output {VISIBLE_OUT}+{THINKING_OUT} thinking; {GENERATIONS:.2f} generations/report (first-pass rate {FIRST_PASS_RATE:.0%})\n")
    print("Cost per approved report (USD)")
    print("model".ljust(40) + "".join(m.rjust(14) for m in modes))
    for name, p in PRICES.items():
        print(name.ljust(40) + "".join(f"{cost_per_report(p, m):14.4f}" for m in modes))
    print("\nOne generation, no discounts, breakdown (USD)")
    for name, p in PRICES.items():
        inp, out, *_ = p
        print(f"{name}: prefix {STATIC_PREFIX*inp/M:.4f}, client {CLIENT_INPUT*inp/M:.4f}, "
              f"output {(VISIBLE_OUT+THINKING_OUT)*out/M:.4f}, total {cost_one_generation(p, False):.4f}")
    print("\nMonth-end run of 40 reports incl. one cache write (USD)")
    for name, p in PRICES.items():
        print(name.ljust(40) + "".join(f"{run_cost(p, m, 40):14.3f}" for m in modes))
    # Sensitivity: thinking tokens doubled
    print("\nSensitivity, Sonnet 5.5 sync, no cache: thinking 1,500 -> 4,000 tokens")
    THINKING_OUT = 4_000
    p = PRICES["Claude Sonnet 5.5 (claude-sonnet-5-5)"]
    print(f"{cost_per_report(p, 'none'):.4f}")

    # ---- Fully loaded cost per approved report (Sonnet 5.5 drafting) ----
    THINKING_OUT = 1_500
    son = PRICES["Claude Sonnet 5.5 (claude-sonnet-5-5)"]
    hai = PRICES["Claude Haiku 5.5 (claude-haiku-5-5)"]
    opu = PRICES["Claude Opus 5.5 (claude-opus-5-5)"]
    # Haiku tone/claim screen per draft: 1,200 in, 300 out (assumption)
    screen = GENERATIONS * (1_200 * hai[0] + 300 * hai[1]) / M
    # Opus judge on 10% of approved reports, via Batches: 7,200 in, 1,500 out (assumption)
    judge_one = (7_200 * opu[0] + 1_500 * opu[1]) / M * 0.5
    judge = 0.10 * judge_one
    d_sync = cost_per_report(son, "none")
    d_cache = cost_per_report(son, "cache")
    d_batch = cost_per_report(son, "batch")
    print("\nHeadline planning figures, Sonnet 5.5, fully loaded (USD per approved report)")
    print(f"HEADLINE interactive, no cache, no batch: draft {d_sync:.4f} + screen {screen:.4f} "
          f"+ judge {judge:.4f} = {d_sync + screen + judge:.4f}")
    print(f"Upside: warm cache, sync:               {d_cache + screen + judge:.4f}")
    print(f"Upside: month-end batch, uncached:      {d_batch + screen + judge:.4f}")
    print(f"Upside: batch + cache (best case):      {cost_per_report(son, 'batch+cache') + screen + judge:.4f}")
    w5 = run_cost(son, "batch+cache", 40) - cost_per_report(son, "batch+cache") * 40
    w1 = run_cost(son, "batch+cache", 40, ttl_1h=True) - cost_per_report(son, "batch+cache") * 40
    print(f"Cache write per batch run, Sonnet: 5-min TTL {w5:.4f}, 1-hour TTL {w1:.4f} "
          f"({w1/40:.5f} per report over 40)")
    # Stress case: Opus 5.5, no cache, 4,000 thinking tokens, 3 drafts
    stress = 3 * (STATIC_PREFIX * opu[0] + CLIENT_INPUT * opu[0] + (VISIBLE_OUT + 4_000) * opu[1]) / M
    print(f"Stress case (Opus 5.5, no cache, 4,000 thinking, 3 drafts): {stress:.4f} "
          f"({stress/(d_sync + screen + judge):.1f}x headline)")
    # Break-even review minutes at Rs 600/hour = $7.06/hour (ASSUMPTION)
    loaded = d_sync + screen + judge
    print(f"Break-even review time saved (headline, Rs 600/hour = $7.06/hour): {loaded/(RATE_USD_HR/60):.2f} min")
    print(f"Break-even review time saved (batch+cache best case, Rs 600/hour = $7.06/hour): "
          f"{(cost_per_report(son, 'batch+cache') + screen + judge)/(RATE_USD_HR/60):.2f} min")
    # Time-saved sensitivity (ASSUMPTION: Rs 600/hour = $7.06/hour; base case 25 min = 40 by hand - 15 review)
    print("\nTime-saved sensitivity (USD per report at Rs 600/hour = $7.06/hour; headline AI cost)")
    for m in (2, 5, 10, 20, 25):
        v = m / 60 * RATE_USD_HR
        print(f"{m:>3} min saved: value {v:.2f}, AI cost {loaded:.4f} = {loaded/v:.1%} of value, net {v - loaded:.2f}")
    # Offline eval run: 60 golden cases, one Sonnet draft each (batch, no cache) + Opus judge (batch)
    gen = 60 * cost_one_generation(son, False) * 0.5
    print(f"\nOffline eval run (60 cases): drafts {gen:.2f} + judge {60*judge_one:.2f} = {gen + 60*judge_one:.2f}")

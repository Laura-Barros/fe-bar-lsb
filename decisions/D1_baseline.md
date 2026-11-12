# D1 — Baseline definition & post-promo dip

**Status:** Decided, **revised after testing (2026-11-11)** · **Owner:** Laura Barros · **Feeds into:** D2 (lift model target), D3 (ROI = profit on net incremental volume)

## Context
The baseline is the volume a store × product would have sold in a given week **without the promotion**. Everything downstream depends on it: **gross lift** = actual promo-week volume − baseline; **net lift** = gross lift − post-promo dip; **ROI** uses net lift.

Coca-Cola volume is **strongly seasonal**: summer, July 4th, Memorial Day, Labor Day, Thanksgiving/Christmas, Super Bowl. A baseline that ignores seasonality lets summer and holiday promos take credit for volume driven by weather and holidays.

## Decision (v2, current)
**Baseline = trailing 8 clean-week average × last year's holiday index** (holiday weeks only), where a clean week is not on promo and not in a 2-week post-promo window, and the holiday index = clean holiday-week volume ÷ trailing 8-week average, pooled by category × holiday for the previous year. **Lift is reported net of the post-promo dip** over a **fixed 2-week post window**.

## Updated after testing
v1 was "same week last year (holiday-aligned) × 13-week trend factor". Tested against the generator's true baseline (weeks 65–157, `evidence/PHASE_02.md` E-0202), v1 was the least accurate option:

| Baseline | Weekly WAPE | Holiday-week WAPE | Promo lift WAPE |
|---|---|---|---|
| v1: LY week × trend | 0.204 | 0.250 | 0.139 |
| 8-week clean average only | 0.133 | 0.239 | 0.123 |
| **v2: 8-week average × LY holiday index** | **0.112** | **0.110** | **0.110** |

Why v1 lost: a single LY week is noisy and half of all weeks are promo or post-promo, and the ratio of two noisy 13-week windows adds more error. The smooth summer curve is already captured by a recent 8-week level; only holiday spikes need last year's information, and pooling the holiday uplift across stores makes it stable.

## Options considered

| Option | Outcome |
|---|---|
| 8-week clean rolling average only | Rejected: good on normal weeks (0.112) but misses holiday spikes (0.239). |
| Same week LY × trend factor (v1) | **Replaced** after testing (0.204). |
| **8-week average × LY holiday index (v2)** | **Chosen.** Most accurate on every slice; still one sentence to explain. |
| Modeled baseline (ML with promo features off) | Deferred to v2 production. More effects, but harder to explain and model error flows into ROI. |

## Specification
- **Clean week:** `NOT on_promo` and no promo in the previous 2 weeks.
- **Level:** average of clean weeks in the 8 weeks before week *w* (store × product).
- **Holiday index:** `SUM(clean holiday-week volume) ÷ SUM(trailing 8-week average)` per category × holiday × year; applied to the same holiday next year. Moving holidays are matched by name, not week number.
- **Fallbacks:** holiday with no LY index → index 1.0 (`rolling8_no_ly_index`); fewer than 1 clean week in the last 8 → no baseline (`no_history`, flagged for the app).
- **Post-promo dip:** `net_lift = Σ(promo weeks)[actual − baseline] − Σ(2 post weeks) max(0, baseline − actual)`. Only positive dips are subtracted; if another promo starts inside the post window the dip isn't measured and the overlap is flagged.
- **Code:** `src/lakeflow/03_gold.sql` (`gold_holiday_index`, `gold_baseline`, `gold_promo_net_lift`).

## Trade-offs accepted
- **Short memory:** a sudden level change takes ~8 weeks to flow through fully.
- **Holiday index pooled by category:** a brand or store with an unusual holiday pattern gets the category average.
- **Slight under-forecast** (bias −3%) because the trailing window lags the summer ramp-up; acceptable and conservative.
- **Competitor activity not modeled in the demo** (see production note).
- **One fixed 2-week window** may under-count forward buying on large multi-packs.
- **Conservative net lift:** no halo credit. Intended.

## Why this matters to the business
- **Holidays:** July 4th and Thanksgiving promos don't take credit for volume the holiday would have brought anyway — the exact promos most likely to lose money.
- **Forward buying:** promos that only pull purchases forward aren't counted as incremental.
- **Trust:** the baseline method was chosen by testing against known truth, not by assumption.

## Evidence
- [x] Baseline vs. true baseline, three methods compared (E-0202, sandbox).
- [ ] Same comparison on the workspace pipeline run (E-0203).
- [ ] Gross vs. net lift per promo and the number of promos whose ROI changes sign once the dip is subtracted.

## Production note: competitor promotions
Out of scope for the demo. **If competitor data is available** (e.g. Nielsen/Circana or retailer feeds), add it as a baseline adjustment (scale by the change in competitor promo activity) or as a D2 model feature.

## Open items
- ~~Baseline method~~ → **Resolved:** v2 after testing (Q-005).

# DECISIONS.md — Promo Lift & ROI Copilot

Owner: Laura Barros · FE Bar build · CONA Trade Promotion Optimization use case · synthetic data only. Each decision: context, choice, rejected options, trade-offs. Run results: `EVIDENCE.md`.

## D1 — Baseline & post-promo dip (revised after testing)
**Context:** baseline = volume a store × product would sell without the promo; gross lift = actual − baseline; net lift = gross lift − post-promo dip. Soft-drink volume is seasonal with holiday spikes.
**Decision (v2):** baseline = trailing 8 clean-week average × last year's holiday index (holiday weeks only). Clean week = not on promo and not within 2 weeks after one. Holiday index = clean holiday-week volume ÷ trailing 8-week average, pooled by category × holiday, applied the next year (moving holidays matched by name). Net lift subtracts only positive dips over a fixed 2-week window; overlapping promos are flagged, not netted.
**Tested against true baseline (E-0202, E-0203), WAPE:**

| Method | All weeks | Holiday weeks | Promo lift |
|---|---|---|---|
| v1: same week last year × 13-wk trend | 0.204 | 0.250 | 0.139 |
| 8-week clean average only | 0.133 | 0.239 | 0.123 |
| **v2: 8-week average × LY holiday index** | **0.112** | **0.110** | **0.110** |

v1 lost because a single LY week is noisy, half of all weeks are promo or post-promo, and a ratio of two noisy 13-week windows adds error. Only holiday spikes need last year's information.
**Trade-offs:** ~8-week lag on level changes; holiday index pooled by category; −3% bias (conservative); fixed 2-week window; no competitor data (production: baseline adjustment or D2 feature). **Code:** `src/lakeflow/03_gold.sql`.

## D2 — Lift model
**Context:** predict lift for a planned promo before it runs. Target `lift_ratio` = promo volume ÷ D1 baseline. Features: effective discount, display, feature, pack, duration, holiday week, retailer, store cluster, promos in the last 13 weeks.
**Decision:** LightGBM (monotonic in discount; top-3 driver contributions feed the LLM explanation) compared with a log-log regression on one time-based holdout (train → ~3-month validation → last ~6 months test). LightGBM becomes `@champion` only if WAPE is better and ROI sign accuracy is not worse; the regression was planned as the fallback for thin history, but LightGBM also won on that subset (E-0302), so it stays the challenger only. Multi-buy → effective discount = 1 − offer price ÷ (quantity × regular price).
**Rejected:** regression only (misses interactions); boosting only (no reference); hierarchical Bayesian (v2: uncertainty ranges and thin history, too slow for the deadline); optimization solver (answers "which promos to run", which CONA's TPO engine already does); AutoML.
**Result (E-0302):** LightGBM lift WAPE 0.192 vs. log-log 0.250 vs. naïve 0.463; ROI sign accuracy 0.710 vs. 0.654 vs. 0.528 → LightGBM is `@champion`.
**Trade-offs:** two models to maintain; driver contributions are not causes; no uncertainty ranges in the demo; multi-buy priced like a cut at the same effective % (checked by split error).

## D3 — ROI formula
**Decision:** gross-profit ROI net of cannibalization.
```
trade_spend    = discount per unit case × ALL promo-week cases + fixed fees
incremental_GP = net incremental cases × margin − cannibalized cases × sister margin
ROI            = (incremental_GP − trade_spend) ÷ trade_spend   (+ incremental $, break-even lift)
```
The discount is paid on baseline volume too — the main reason promos lose money. Sister group = same brand, all versions and packs. **Actual (revised after testing, E-0301):** sister shortfall vs. the D1 baseline *minus the noise floor* seen in weeks with no same-brand promo, shared across that week's promos and capped at the promo's gross lift; the raw shortfall overstated cannibalization 2.4×. **Planned:** historical rate per promoted pack from training weeks. Defined once as UC function `promo_roi()` used by gold tables, endpoint, app and Genie.
**Rejected:** revenue ROI (rewards deep discounts); GP without cannibalization (overstates); full P&L (no logistics or retailer-margin data; production); ROI % or $ alone.
**Trade-offs:** synthetic costs are illustrative; measured cannibalization is ~0.6× truth (conservative noise-floor correction), so measured ROI is optimistic on the most cannibalizing packs; no halo credit; no cross-brand cannibalization (water is the control group).

## D4 — Scenario storage
**Decision:** Lakebase (Postgres) holds draft and what-if scenarios: `promo_scenario`, `promo_scenario_line` (with the saved prediction and model version) and status history; draft → submitted → approved; a version column gives optimistic locking. Delta gold holds history, training data and Genie tables. Lookup data syncs Delta → Lakebase read-only. A planned hourly job (not built yet) merges approved scenarios into `gold_approved_promo_plan` (watermark, idempotent on scenario + version) for planned vs. actual. Bottler security on both sides: UC row filter and Postgres row-level security.
**Rejected:** Delta only (slow small writes, update conflicts); Lakebase only (poor for analytics); external database (outside UC); dual write (drift); CDC (production: near-real-time and full edit history, at always-on cost).
**Trade-offs:** two stores and two security policies; Genie up to 1 hour behind; saved predictions frozen at approval on purpose.

## D5 — Genie space
**Decision (approved by Laura, 2026-11-16):** one Genie space, `01f1dfaeb33b1d869fd5c35991cd1ff5`, over five gold tables: `gold_promo_roi` (main), `gold_promo_net_lift`, `gold_sales_weekly`, `gold_baseline`, `gold_holiday_index`. Silver tables and the cannibalization table are left out (ROI already carries `cannibalized_cases`; sales carries brand, pack and retailer), keeping the table list short for better answers. One text instruction holds definitions (promo, lift in unit cases, ROI, discount as a fraction), the synthetic label and formatting conventions; six validated example SQLs and the same six as benchmarks.

**Trade-offs:** Genie runs as the asking user, so the D3/D4 row filter applies (good for bottler separation; others need a `bottler_access` row). Formatting conventions were added after a first benchmark run scored 1/6 on rounding and scale differences, not wrong logic (E-0601). Benchmarks repeat the example questions, so unseen questions were also checked. The instruction also lists exact pack and brand values, after the end-to-end test found Genie filtering on `'12-pack'` (E-0701). Planned vs. actual waits for `gold_approved_promo_plan`.

## D6 — Who owns the numbers
**Decision (approved by Laura, 2026-11-17; VP-level scorecards to confirm with the customer):** the copilot is sold to two executives at a CONA-style bottler (fictional personas, synthetic data). Bottler executive bonus plans are public and scored on profit, revenue and cash (Coca-Cola Consolidated FY2025: EBIT 40%, free cash flow 40%, revenue 20%; Coca-Cola Europacific Partners 2025: operating profit 50%, revenue 30%, operating free cash flow 20%; 2026 proxy and 2025 annual report p.108, full sources on deck slide 17), and bottlers report net sales revenue and EBIT per unit case. The **VP, Revenue Growth Management** owns the promotion levers behind those measures; the **CFO** answers for them. Public plans cover senior executives only, so VP-level scorecards stay to be confirmed in discovery.

| Scored on (public) | Our number (3 fiscal years, synthetic, E-0702) |
|---|---|
| EBIT / operating profit (40–50%) | Promotions lost $1.29M: −$9.9 per $100 of trade spend, −$0.17 per unit case |
| Revenue (20–30%) | Trade spend is 11.0% of gross revenue; 6.2% went to promotions that lost money |
| Free cash flow (20–40%) | $7.4M of $13.0M (57%) paid out on promotions that lost money; about $2.5M a year |
| RGM lever: promo spend | 41% of promotions pay back; losers lost $3.18M (about $1.05M a year, an upper bound assuming perfect foresight) |

**Measured vs. projected:** figures are measured with the governed ROI function; the recoverable amount is an upper bound, not a forecast. Generator truth is worse (−$1.98M on $13.49M; 62% of spend on losers), so measured figures are conservative.
**Rejected:** analyst-only framing (no budget owner); naming a real executive (no customer engagement; synthetic data).
**Trade-offs:** dollars come from 60 stores and 2 bottlers; the per-$100 and per-case views should carry to a real customer.

## Production roadmap
Competitor promos (D1) · hierarchical Bayesian with uncertainty (D2) · full P&L, halo, cross-brand cannibalization (D3) · CDC Lakebase → Delta (D4).

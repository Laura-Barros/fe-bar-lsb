# D2 — Lift model choice

**Status:** Decided · **Owner:** Laura Barros · **Depends on:** D1 · **Feeds into:** D3 (ROI uses predicted lift), the Gen AI explanation step, D4 (predictions saved with each scenario)

## Context
D1 calculates the baseline with a rule, so the model only predicts **how much a planned promo adds on top of it**, *before* it runs: "12-packs at 3 for $15 with a display at Retailer X over July 4th: what will it add?"

**Target:** `lift_ratio = net promo volume ÷ D1 baseline` (puts large and small stores on the same scale). Predicted cases = `lift_ratio × baseline`.

**Features:** discount depth % (multi-buys converted, §0); promo type (price cut, display, feature ad); pack type; duration; holiday/season week; retailer and store cluster; promo frequency in the last 13 weeks (fatigue). No competitor features (see D1).

## Decision
**Two models compared on the same holdout:**
- **Main model:** LightGBM, explained with SHAP.
- **Reference and fallback:** log-log regression.

The main model is chosen **on holdout evidence**, not by assumption.

## Options considered

| Option | Outcome |
|---|---|
| A. Log-log regression only | Rejected as the only model. Very explainable, but misses how promo types combine (display + 30% off ≠ sum of the two). |
| B. Gradient boosting only | Rejected as the only model. No reference, so no evidence it's worth the complexity. |
| C. Hierarchical Bayesian | **Deferred to v2** (production note). Best for thin history plus uncertainty ranges, but too slow and risky for Nov 30. |
| **D. A + B side by side** | **Chosen.** Proves the trade-off with data; keeps an explainable fallback. |
| Optimization solver (MILP/Gurobi) | Out of scope: answers "which promos to run", not "what will this promo do". CONA's TPO engine already covers it. |
| AutoML | Not used for the final model; leaves too few decisions of our own. |

## Specification

**0. Multi-buy → effective discount %** (silver → gold)

`effective_discount = 1 − offer_price ÷ (qty_required × regular_unit_price)`
- 3 for $15 on a $6.99 12-pack → 1 − 15 ÷ 20.97 = **28.5%**. BOGO = **50%**; buy 2 get 1 free = **33.3%**.
- `regular_unit_price` = shelf price in the last non-promo week, not list price.
- One `discount_pct` feature covers price cuts and multi-buys. Display and feature-ad flags stay separate. Raw offer fields stay in silver for auditing.

**1. Log-log regression**

`log(lift_ratio) = β₀ + β_disc·log(1 − discount) + β_type·promo_type + β_pack·pack + β_hol·holiday + β_fat·promo_freq_13w + ε`
- Per category, or pooled with category interactions. Sign checks: deeper discount → more lift; more promo fatigue → less lift. Wrong signs are investigated, not hidden.

**2. LightGBM**
- **Monotonic constraint** on discount depth (lift can't fall as the discount deepens).
- Light tuning: ~20–30 Hyperopt/Optuna trials on the validation window.
- **SHAP** per prediction; the **top 3 drivers** feed the Gen AI explanation ("Display +18%, July 4th week +12%, fatigue −6%").

**3. Evaluation**
- **Time-based split:** train on the earliest data → validate on the next ~3 months → **test on the most recent ~6 months**. Never random.
- **Naïve reference to beat:** average past lift for the same promo type × pack.
- **Metrics:** WAPE on net lift; bias (over-forecasting is worse: it approves unprofitable spend); **ROI sign accuracy** (correct profitable/unprofitable call, using D3's `promo_roi()`).
- **Champion rule:** LightGBM becomes `@champion` only if it beats the regression on WAPE **and** isn't worse on ROI sign accuracy. Otherwise the regression wins. Either result is documented.

**4. Fallback routing:** fewer than **3 past promos of that type** → regression, flagged `model_used = 'fallback_regression'`, shown as lower confidence.

**5. Databricks**
- MLflow tracking; both models registered in Unity Catalog (`promo_copilot.ml.lift_lgbm`, `promo_copilot.ml.lift_loglog`) with `@champion` / `@challenger` aliases.
- **One serving endpoint** (pyfunc) does the routing and returns `lift_ratio`, cases, top-3 drivers, `model_used`, model version.
- Features come from the gold tables, so training and serving use the same feature logic.

## Trade-offs accepted
- **Two models to maintain:** accepted, because the comparison is the evidence behind the decision.
- **SHAP shows contributions, not causes:** the explanation says "the model expects…", not "the display caused…".
- **No uncertainty ranges in the demo:** those come with v2 Bayesian.
- **Limited help for brand-new products:** neither model borrows strength across products.
- **Light tuning only:** deadline and explainability come first.
- **Multi-buy = price cut at the same effective %:** may miss per-trip effects. Checked with a split error; an `is_multibuy` flag is v2 if needed.

## Why this matters to the business
- **ROI sign accuracy** measures the decision analysts actually make: whether to run the promo.
- **Plain-language drivers** address the main reason category managers reject model recommendations.
- **Bias tracking** protects against approving promos that lose money.

## Evidence to commit
- [ ] Holdout WAPE, bias and ROI sign accuracy for naïve vs. regression vs. LightGBM in one table.
- [ ] Regression coefficients with sign checks.
- [ ] SHAP summary, plus 2–3 promos with their top-3 drivers.
- [ ] MLflow run IDs and the Unity Catalog registry with the `@champion` alias.
- [ ] Sample endpoint request/response (JSON).
- [ ] Multi-buy conversions table; holdout WAPE split by multi-buy vs. price cut.

## Production note: hierarchical Bayesian model (v2)
- **Borrows strength** across category → brand → product → store cluster, so new or rarely promoted products start from their group's response.
- **Uncertainty ranges**, e.g. "lift +15–28%, 72% chance of positive ROI".
- **Costs:** MCMC is slow, so predictions are precomputed in batch (gold table → synced to Lakebase); needs more statistical expertise.
- **Path:** add as `@challenger`; promote if it wins on ROI sign accuracy for thin-history products.

## Open items
- Confirm the 3-promo fallback cutoff against the synthetic data distribution.
- ~~Multi-buy handling~~ → **Resolved:** effective discount % (§0).

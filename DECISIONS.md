# DECISIONS.md — Promo Lift & ROI Copilot

FE Bar build · CONA Trade Promotion Optimization (TPO) use case · synthetic data only · Owner: Laura Barros

## Problem
Coca-Cola bottler RGM analysts build promo deal books by hand and can't tell which promotions add volume, which just pull purchases forward or move shoppers between packs, and which lose money. The Copilot predicts **net lift and profit ROI for a planned promotion before it runs**, explains why in plain language, and lets analysts save, compare and approve scenarios.

## Decisions

| # | Decision | Choice | File |
|---|---|---|---|
| D1 | Baseline & post-promo dip | 8-week clean average × last year's holiday index (**revised after testing**, was LY × trend); lift net of a fixed 2-week post-promo dip | `decisions/D1_baseline.md` |
| D2 | Lift model | LightGBM + SHAP as champion candidate, log-log regression as reference and fallback; time-based holdout; multi-buy → effective discount % | `decisions/D2_lift_model.md` |
| D3 | ROI formula | Gross profit ROI net of cannibalization; discount on all promo-week cases; ROI %, $ and break-even lift; one UC function `promo_roi()` | `decisions/D3_roi.md` |
| D4 | Scenario storage | Lakebase for scenarios, Delta for history and analytics; synced lookup tables; hourly copy-back of approved plans; bottler security on both sides | `decisions/D4_storage.md` |

## How the decisions connect
1. **D1** sets the baseline and net lift for every past promo (Delta gold).
2. **D2** learns from that history and predicts `lift_ratio` for a planned promo, with top-3 drivers.
3. **D3** turns predicted (or actual) lift into ROI with one governed function.
4. **D4** saves each scenario, with its prediction and model version, in Lakebase, and copies approved plans back to Delta.
5. **Genie** compares planned vs. actual ROI, and the results feed the next D2 retraining.

## Platform coverage (FE Bar stages)
- **Lakeflow:** bronze → silver → gold pipeline; hourly copy-back job (D4).
- **Unity Catalog:** bottler row filters, sensitive tags on margin columns, `promo_roi()` function, registered models with aliases.
- **Lakebase:** scenario tables with Postgres row-level security; synced lookup tables.
- **ML / Gen AI:** D2 models on a serving endpoint; LLM explanation grounded in SHAP drivers.
- **Genie:** over gold tables, using `promo_roi()` and planned vs. actual.
- **Databricks App:** Promo Planner.

## Production roadmap (v2)
- **Competitor promotions** as a baseline adjustment or model feature (D1).
- **Hierarchical Bayesian lift model** with uncertainty ranges (D2).
- **Full P&L, halo effects, cross-category cannibalization** (D3).
- **CDC from Lakebase to Delta** for near-real-time planned vs. actual and full edit history (D4).

## File format
Each decision file has the same sections: Context · Decision · Options considered · Specification · Trade-offs accepted · Why this matters to the business · Evidence to commit · Production note · Open items. Each file stays under the scorer's 9,000-character limit. Evidence and run results are tracked in `evidence/` and `validation/TEST_LOG.md`.

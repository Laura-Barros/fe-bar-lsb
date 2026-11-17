# fe-bar-lsb — Promo Lift & ROI Copilot

Predicts whether a planned trade promotion will **pay back** for a Coca-Cola-style bottler before it runs, and explains why. Built for the VP of Revenue Growth Management (owns promo payback rate and trade-spend ROI) and the CFO (owns trade spend at risk), used day to day by RGM analysts, and aligned to CONA's Trade Promotion Optimization priority (D6). **All data is synthetic**; brands are fictional.

## Problem
RGM analysts build promo deal books by hand. They can't easily tell which promotions add volume, which only pull purchases forward or shift shoppers between packs, and which lose money once the discount on baseline volume is counted. In the synthetic data, 57% of trade spend ($7.4M of $13.0M over three years, about $2.5M a year) went to promotions that did not pay back (E-0702).

## Solution (end-to-end on Databricks)
| Stage | What it does | Where | Status |
|---|---|---|---|
| Synthetic data | Seeded sales and promo data with known true effects | `src/generation/`, `notebooks/01_generate_data.py`, `config.yaml` | Verified |
| Lakeflow | Bronze → silver (expectations) → gold, incl. D1 baseline and net lift | `src/lakeflow/` | Verified |
| Unity Catalog | Bottler row filter, governed ROI function, registered models | `src/uc/` | Verified |
| ML / Gen AI | Lift model (LightGBM vs. log-log), governed ROI function | `notebooks/03_train_lift_models.py`, `src/uc/01_promo_roi.sql`, `src/lakeflow/04_roi.sql` | Verified |
| Lakebase | Promo scenarios, approvals, saved predictions | `src/lakebase/` | Verified |
| Databricks App | Promo Planner for analysts; lift from the served `@champion` model | `app/` | Verified |
| Genie | Natural-language questions on gold tables | Space `01f1dfaeb33b1d869fd5c35991cd1ff5` (D5) | Verified |

## Synthetic data
Seeded (42) with known true effects, so every decision is scored against ground truth (`config.yaml`, `src/generation/`, `notebooks/01_generate_data.py`). **Scope:** 157 weeks from 2024-01-01, 2 bottlers, 60 stores (grocery, mass, club, convenience), 26 products (3 fictional brands × Regular/Zero × 4 packs, plus 2 water controls), about 245K store-product-weeks. **Built in:** trend and a brand shock, seasonality, 7 holidays, price sensitivity by pack, display and feature effects, promo fatigue, a 2-week forward-buying dip, same-brand cannibalization, a 6× lift cap, stock-outs and a store remodel. **Planted:** Classic Cola 12-pack at 40% off with display and feature on every July 4th and Thanksgiving (all lose money), plus 16 overlap cases. **Truth** (baseline, lift, dip, cannibalization, `truth_promo_roi`) sits in a separate Volume and is never used for training. **Tuning:** the first config gave 7.9% profitable promos; lower price sensitivity, halved COGS and 10–30% price cuts gave 35% (T-0101–0103).

## From pilot to program
Mapped to the revenue growth management levers bottlers publish (net sales revenue = volume × price × mix − discounts):
1. **Now, promo spend:** predict ROI before a promotion runs, rank and drop the losers; one category, one bottler.
2. **Next, terms and conditions:** make customer investment conditional on predicted payback; write approved plans back to the shared promotion and rebate platform (to confirm in discovery); track planned vs. actual.
3. **Scale, pricing and mix:** reuse the price response for value-driven pricing and pack and channel mix; the per-bottler row filter fits a platform shared by many bottlers.

## Public sources (checked 2026-11-17)
- Coca-Cola Consolidated, 2026 proxy statement (SEC, filed 2026-03-23), Annual Bonus Plan FY2025: EBIT 40%, free cash flow 40%, revenue 20%.
- Coca-Cola Europacific Partners, 2025 Annual Report and Form 20-F, remuneration report p.108: comparable operating profit 50%, revenue 30%, operating free cash flow 20%.
- Coca-Cola İçecek, investor presentation (2026-06-01), "Disciplined Revenue Growth Management": net sales revenue = volume × price × mix − discounts; levers: pricing, mix, terms and conditions, promo spend; NSR and EBIT per unit case.
- CONA Services (conaservices.com): "Pricing / Trade Promotion Management" lists promotion and rebates management and revenue growth management; "owned and governed by our participating Bottlers".
- EY, Sequoya Analytics and the Promotion Optimization Institute, "Can smarter pricing and promotion reduce the emphasis on discounting?" (2016): 2,000+ US CPG promotion events; close to 20% of manufacturer revenue on trade promotion; nearly 70% of events lost money.

## Repo guide
- `DECISIONS.md` — design decisions D1–D6, options rejected and trade-offs
- `EVIDENCE.md` — run results, readable as text
- `BUILD_LOG.md` — build rules, phases, test log, open issues, AI tools used, journal

## How to run
1. Create schema `promo_copilot` with Volumes `landing` and `truth` in your catalog; update `paths` in `config.yaml`.
2. Run `notebooks/01_generate_data.py` (serverless, ~20 s).
3. Run `src/uc/00_setup.sql` in the SQL editor.
4. Create an ETL pipeline with the three files in `src/lakeflow/` (default catalog/schema = yours) and run it.
5. Run `src/uc/90_evidence_queries.sql` to check row counts and baseline accuracy.
6. Run `src/uc/01_promo_roi.sql`, add `src/lakeflow/04_roi.sql` to the pipeline and run it, then run `notebooks/03_train_lift_models.py`.
7. Run `src/lakebase/02_scenario_tables.sql` in Lakebase project `promo-copilot` (production branch).
8. Serve `lift_lgbm@champion` as a scale-to-zero Model Serving endpoint (`promo-lift-champion`).
9. Deploy `app/` as a Databricks App from this repo (source path `app`) with the Lakebase branch, a SQL warehouse and the endpoint as resources; give its service principal `SELECT` on the schema and a `*` row in `bottler_access`.
10. Create the Genie space described in D5 (evidence E-0601).

Owner: Laura Barros.

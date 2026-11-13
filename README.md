# fe-bar-lsb — Promo Lift & ROI Copilot

Predicts whether a planned trade promotion will **pay back** for a Coca-Cola-style bottler before it runs, and explains why. Built for bottler Revenue Growth Management (RGM) analysts, aligned to CONA's Trade Promotion Optimization priority. **All data is synthetic**; brands are fictional.

## Problem
RGM analysts build promo deal books by hand. They can't easily tell which promotions add volume, which only pull purchases forward or shift shoppers between packs, and which lose money once the discount on baseline volume is counted.

## Solution (end-to-end on Databricks)
| Stage | What it does | Where | Status |
|---|---|---|---|
| Synthetic data | Seeded sales and promo data with known true effects | `src/generation/`, `notebooks/01_generate_data.py`, `config.yaml` | Verified |
| Lakeflow | Bronze → silver (expectations) → gold, incl. D1 baseline and net lift | `src/lakeflow/` | Verified |
| Unity Catalog | Bottler row filter, governed ROI function, registered models | `src/uc/` | Verified (second-user test pending) |
| ML / Gen AI | Lift model (LightGBM vs. log-log), governed ROI function | `notebooks/03_train_lift_models.py`, `src/uc/01_promo_roi.sql`, `src/lakeflow/04_roi.sql` | Verified |
| Lakebase | Promo scenarios, approvals, saved predictions | `src/lakebase/` | Verified |
| Databricks App | Promo Planner for analysts | `app/` | In progress |
| Genie | Natural-language questions on gold tables | Space `01f1dfaeb33b1d869fd5c35991cd1ff5` (D5) | Verified |

## Key results so far
- Generator: 244,920 store-product-weeks, 10/10 validation checks.
- Pipeline: 18 datasets, 0 rows dropped by expectations.
- Lift model (D2): LightGBM error 0.202 vs. 0.254 (log-log) and 0.466 (naïve); calls profitable vs. unprofitable correctly 71% of the time; registered as `@champion`.
- ROI (D3): only 41% of promos pay back; take-home packs (12-pack, 2L) least often (synthetic).
- Baseline (D1): first design lost to simpler methods when tested against ground truth (error 0.204); the revised method reaches **0.112**, and 0.110 on holiday weeks.

## Repo guide
- `DECISIONS.md` — design decisions D1–D4, options rejected and trade-offs
- `EVIDENCE.md` — run results, readable as text
- `BUILD_LOG.md` — phases, test log, open issues, journal
- `SYNTHETIC_DATA.md` — what the generator builds and why
- `AGENTS.md`, `requirements/OFFICIAL_RUBRIC.md` — build rules and FE Bar requirements

## How to run
1. Create schema `promo_copilot` with Volumes `landing` and `truth` in your catalog; update `paths` in `config.yaml`.
2. Run `notebooks/01_generate_data.py` (serverless, ~20 s).
3. Run `src/uc/00_setup.sql` in the SQL editor.
4. Create an ETL pipeline with the three files in `src/lakeflow/` (default catalog/schema = yours) and run it.
5. Run `src/uc/90_evidence_queries.sql` to check row counts and baseline accuracy.
6. Run `src/uc/01_promo_roi.sql`, add `src/lakeflow/04_roi.sql` to the pipeline and run it, then run `notebooks/03_train_lift_models.py`.

Owner: Laura Barros.

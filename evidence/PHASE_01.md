# Phase 01 evidence — synthetic data generator

Status: `IN_PROGRESS` — sandbox test passed; workspace run pending.

## E-0101 — Generator test run (sandbox, not your workspace)
- **Rubric requirement:** Product — "starting from a raw dataset you either generate synthetically"; Industry.
- **Claim:** `notebooks/01_generate_data.py` with `config.yaml` (seed 42) produces the raw and truth tables and passes all 10 validation checks.
- **Environment / run:** Genie code sandbox (pandas), 2026-11-11 20:44 UTC, temp paths instead of Volumes.
- **Steps:** executed all 11 notebook cells in order with the committed `config.yaml`.
- **Observed output:** 244,920 store-product-weeks; 34,117 promo events; 50,929 promo weeks; 7,425,933 unit cases; runtime 16.4 s.

| Check | Expected | Actual | Pass |
|---|---|---|---|
| 53-week year | True | True | ✔ |
| Products | 26 | 26 | ✔ |
| Weeks on promo | 20–25% | 22.4% | ✔ |
| Mix within 5 pts | 50/30/10/10 | 50/30/10/10 | ✔ |
| Water cannibalized | 0 | 0 | ✔ |
| Planted edge cases | 6/6/4 | 6/6/4 (+354 holiday) | ✔ |
| Planted holiday promos lose money | 100% | 100% | ✔ |
| Normal promos profitable | 30–60% | 35.4% | ✔ |
| At lift cap | < 5% | 4.2% | ✔ |
| Reduction-capped weeks | < 2% | 0.94% | ✔ |

**Share of normal promos profitable, by pack × discount band (synthetic):**

| Pack | Display only | ≤15% | 15–25% | 25–35% |
|---|---|---|---|---|
| 12-pack | 0.27 | 0.01 | 0.00 | 0.00 |
| 2L | 0.19 | 0.00 | 0.00 | 0.00 |
| 6-pack minis | 0.96 | 0.62 | 0.66 | 0.59 |
| 20oz | 0.98 | 0.61 | 0.73 | 0.74 |
| Water 24-pack | 0.31 | 0.02 | 0.04 | 0.02 |

Planted holiday promos: 354 events, median ROI −0.55, total incremental profit −$192K on $343K trade spend (synthetic).

- **Status:** PASS (sandbox) — **not yet VERIFIED**.
- **Limitations:** not run on Databricks compute or Volumes; values are synthetic by design and prove the generator, not business results.
- **Follow-up:** Laura — run in workspace, record E-0102.

## E-0102 — Generator run in workspace
- **Environment / run:** Laura's workspace, serverless, 2026-11-11 12:59 PM PT; Volumes `/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing` and `/truth`.
- **Observed (cell 8, screenshot):** sales_weekly rows = 244,920 (matches E-0101); total unit cases = 7,427,155 (sandbox 7,425,933, +0.02%); anomalies: stock-out 2,219, remodel 102 (sandbox 2,323 total). Small differences come from library versions in the random draws, so results are close but not bit-identical to the sandbox.
- **Cell 10 validation table:** `PENDING` (paste here)
- **Status:** PARTIAL — row counts match; checks not yet recorded.

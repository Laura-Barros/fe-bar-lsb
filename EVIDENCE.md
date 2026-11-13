# EVIDENCE.md — run proof, readable as text

Rule: a requirement is `VERIFIED` only with a real workspace run recorded here. Sandbox = code sandbox test before the workspace run. All figures are synthetic.

## Phase 00 — Design
- **E-0001** D1–D4 decided with alternatives (`DECISIONS.md`) — PASS (documentation).
- **E-0002** Workspace has Lakeflow, UC, serverless SQL — VERIFIED via E-0102/E-0203. Lakebase, Apps, Model Serving — VERIFIED via E-0401, E-0501; Genie — PENDING.

## Phase 01 — Synthetic data (VERIFIED)
- **E-0101 (sandbox, 2026-11-11):** first config failed 3 of 10 checks (7.9% profitable promos, 15.7% at lift cap); tuned config passed 10/10.
- **E-0102 (workspace, 2026-11-11 5:23 PM PT, serverless, refactored `src/generation/`):** 244,920 store-product-weeks; 7,427,155 unit cases; stock-outs 2,219, remodel 102. Checks 10/10:

| Check | Target | Result |
|---|---|---|
| 53-week year | True | True |
| Products | 26 | 26 |
| Weeks on promo | 20–25% | 22.5% |
| Mix within 5 pts | 50/30/10/10 | 50/30/10/10 |
| Water cannibalized | 0 | 0 |
| Planted cases | 6/6/4 | 6/6/4 (+354 holiday) |
| Planted holiday promos lose money | 100% | 100% |
| Normal promos profitable | 30–60% | 35.6% |
| At lift cap | < 5% | 4.2% |
| Reduction-capped weeks | < 2% | 0.95% |

Share of normal promos profitable by discount band (display-only / ≤15% / 15–25% / 25–35% / >35%): 12-pack 0.25/0/0/0/0 · 2L 0.18/0/0/0/0 · 6-pack minis 0.96/0.58/0.67/0.62/0.01 · 20oz 0.98/0.65/0.73/0.75/0.56 · water 24-pack 0.35/0.03/0.02/0/0. **Story:** take-home packs rarely pay back because the discount is paid on high baseline volume.
- **Refactor check (sandbox, T-0104):** `src/generation/` modules vs. original notebook, same seed → 16/16 CSV files identical.

## Phase 02 — Lakeflow + Unity Catalog (VERIFIED; row-filter user test pending)
- **E-0201 (sandbox):** silver/gold SQL on generator output; found and fixed a CAST failure on empty `offer_price` (`TRY_CAST(NULLIF(...))`).
- **E-0202 (sandbox):** D1 v1 vs. true baseline WAPE 0.204, worse than an 8-week average (0.133) → Laura chose v2 (0.112). See D1 in `DECISIONS.md`.
- **E-0203 (workspace pipeline `promo_copilot_pipeline`, serverless, 2026-11-11):** 18 datasets green, 0 errors/warnings. Rows: bronze/silver/gold sales and `gold_baseline` 244,920; `silver_promo_calendar`, `gold_promo_net_lift` 34,168; `gold_holiday_index` 42. Expectations: 0 rows dropped (promo calendar 4 rules, sales 2 rules). D1 v2 vs. truth (`src/uc/90_evidence_queries.sql`): WAPE 0.112, bias −3.3%; holiday weeks 0.110. Re-run after the refactor: complete.
- **E-0204 Row filter:** second user mapped to `B_NORTH` sees only Bottler North — PENDING.

## Phase 03 — ML + ROI (VERIFIED)
- **E-0301 (sandbox, D3 actual ROI, `src/lakeflow/04_roi.sql`):** first version counted every sister shortfall vs. baseline as cannibalization → 2.4× the true amount, ROI far too low. Revised: subtract the noise floor from weeks with no same-brand promo → 0.60× truth. All 33,876 promos scored; 40% profitable (truth 35%); ROI sign agrees with truth on 63%; planted holiday promos flagged as losing 58% (69% from year 2). Also fixed: window function inside an aggregate (rejected by Databricks SQL).
- **E-0302 (sandbox, D2, `notebooks/03_train_lift_models.py`):** time-based split, train weeks 9–104 (20,096 promos), validation 105–117 (2,949), test 118–156 (8,980).

| Model | Lift WAPE | Bias | ROI sign accuracy |
|---|---|---|---|
| Naïve (mean by mechanic × pack) | 0.463 | +8.1% | 0.528 |
| Log-log regression | 0.250 | +6.6% | 0.654 |
| **LightGBM** (162 rounds, monotone in discount) | **0.192** | +5.8% | **0.710** |

Champion rule → LightGBM `@champion`, log-log `@challenger`. Versus true lift: LightGBM 0.122, log-log 0.169. Top drivers (gain): discount 60%, retailer 9%, pack 9%, mechanic 8%, display 4%. Thin history (<3 past promos of that type, 2,337 test promos): LightGBM still better (0.160 vs. 0.248), so fallback routing is **not** used (D2 updated). Saved model reloads with identical predictions.
- **E-0303 (workspace, 2026-11-12 12:16 PM PT, serverless):** pipeline with `04_roi.sql` built `gold_promo_roi` (33,909 promos). Notebook `03_train_lift_models.py`, MLflow run `3129d997d351409da8525e1cbd801e82`:

| Model | Lift WAPE | Bias | ROI sign accuracy |
|---|---|---|---|
| Naïve | 0.466 | +9.4% | 0.529 |
| Log-log | 0.254 | +6.7% | 0.651 |
| **LightGBM** (166 rounds) | **0.202** | +5.9% | **0.706** |

Champion rule → `lift_lgbm` v1 `@champion`, `lift_loglog` v1 `@challenger` (registered in `serverless_stable_lsb_catalog.promo_copilot`). Top drivers (gain): discount 61%, retailer 10%, mechanic 9%, pack 8%, display 4%; per-promo example: PR025354 discount −22%, pack −11%, feature +12%.
Actual ROI by pack (`90_evidence_queries.sql` #4): all promos 40.7% profitable, median ROI −0.13, incremental profit −$1.29M on $13.0M trade spend · 20oz 45.6% · 6-pack minis 45.2% · 2L 39.0% · 12-pack 37.2% · water 24-pack 9.9% (synthetic). Matches the sandbox within normal run-to-run variation.
- **Status:** PASS — **VERIFIED**.

## Phase 04 — Lakebase (VERIFIED; copy-back to Delta tested with the app)
- **E-0401 (workspace, 2026-11-12 23:23 UTC):** Lakebase project `promo-copilot` (Postgres 17, production branch, scale to zero). `src/lakebase/02_scenario_tables.sql` ran 11/11 statements: schema, `promo_scenario`, `promo_scenario_line` (saved prediction + model version), `scenario_status_history`, row-level security policy, indexes; smoke row returned (B_NORTH, draft, version 1). Note: the table owner bypasses RLS, so isolation is tested separately (E-0402).
- **E-0402 RLS isolation (workspace, 2026-11-12):** attempt 1 FAIL — as Laura, `B_SOUTH` saw 1 row even with `FORCE`; cause: her role has `rolbypassrls = t`. Attempt 2 as ordinary role `rls_tester` (no bypass, SELECT only): `B_SOUTH` sees **0**, `B_NORTH` sees **1** — PASS. The app's service principal must be a non-bypass role.

## Phase 05 — Databricks App (IN_PROGRESS)
- **E-0501 (workspace, 2026-11-13 2:02 PM PT):** app `promo-planner` deployed from git (`main` @ `374729b`, source path `app`, deployment `01f1dfade9371e4e9c70a78a69950caf`, SUCCEEDED, app RUNNING). Resources: Lakebase branch `projects/promo-copilot/branches/production` (`CAN_CONNECT_AND_CREATE`), SQL warehouse `1e9f679de62b35cc` (`CAN_USE`), serving endpoint `promo-lift-champion` (`CAN_QUERY`). Hero flow run in the browser: pick product/discount/display → Score promo → lift, ROI, trade spend → Save to Lakebase → new row in Saved scenarios (saved with `model_name=lift_lgbm`, `model_version=1`).
  **Model serving:** endpoint `promo-lift-champion` serves `lift_lgbm` v1 (`@champion`, scale-to-zero, Small). Direct test: 20% discount + display, grocery, 12pk → log-lift 0.676 (≈2.0× after smearing 1.0209); 40% + display + feature → 1.685 (≈5.5×). The app sends the 12 trained features (typical store: cluster 2, 2 promos in last 13 weeks, week 38, no holiday) and computes ROI with the notebook formula and per-pack dip/cannibalization rates from `serving_config.json`.
  First deploy returned "App not available" (HTTP 502). Fixed from app logs, in order: hard-coded Streamlit port 8501; empty Postgres password (now an OAuth token from `/api/2.0/postgres/credentials`; SDK floor `>=0.60` because preinstalled 0.33 lacked the API); `WAREHOUSE_ID` not mapped; app service principal lacked `USE CATALOG`/`USE SCHEMA`/`SELECT`; `NULL` scores because the `bottler_filter` row filter hid every row from a principal missing in `bottler_access` (mapped to `*`); Save button nested under the Score branch (result now kept in `st.session_state`). Updating the app's resources cleared its git link, so one deploy used a synced workspace path; git deploy was restored afterwards.
  **Limitations:** store cluster, recent-promo count and holiday flag are fixed defaults, not user inputs; mechanic is fixed to `tpr`; baseline is the average over weeks 141–156.
- **Status:** PENDING (deploy and test).

## Phase 06–08
PENDING.

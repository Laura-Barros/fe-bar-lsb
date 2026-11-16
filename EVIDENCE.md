# EVIDENCE.md — run proof, readable as text

Rule: a requirement is `VERIFIED` only with a real workspace run recorded here. Sandbox = code sandbox test before the workspace run. All figures are synthetic.

## Phase 00 — Design
- **E-0001** D1–D4 decided with alternatives (`DECISIONS.md`) — PASS (documentation).
- **E-0002** Workspace has Lakeflow, UC, serverless SQL — VERIFIED via E-0102/E-0203. Lakebase, Apps, Model Serving, Genie — VERIFIED via E-0401, E-0501, E-0601.

## Phase 01 — Synthetic data (VERIFIED)
- **E-0101 (sandbox, 2026-11-11):** first config failed 3 of 10 checks (7.9% profitable promos, 15.7% at lift cap); tuned config passed 10/10.
- **E-0102 (workspace, 2026-11-11 5:23 PM PT, refactored `src/generation/`):** 244,920 store-product-weeks; 7,427,155 unit cases; stock-outs 2,219, remodel 102. Checks 10/10:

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

Normal promos profitable by discount band (display-only / ≤15 / 15–25 / 25–35 / >35%): 12-pack 0.25/0/0/0/0 · 2L 0.18/0/0/0/0 · 6-pack minis 0.96/0.58/0.67/0.62/0.01 · 20oz 0.98/0.65/0.73/0.75/0.56 · water 24-pack 0.35/0.03/0.02/0/0. **Story:** take-home packs rarely pay back because the discount is paid on high baseline volume.
- **Refactor check (sandbox, T-0104):** `src/generation/` modules vs. original notebook, same seed → 16/16 CSV files identical.

## Phase 02 — Lakeflow + Unity Catalog (VERIFIED)
- **E-0201 (sandbox):** silver/gold SQL on generator output; found and fixed a CAST failure on empty `offer_price` (`TRY_CAST(NULLIF(...))`).
- **E-0202 (sandbox):** D1 v1 vs. true baseline WAPE 0.204, worse than an 8-week average (0.133) → Laura chose v2 (0.112). See D1 in `DECISIONS.md`.
- **E-0203 (workspace pipeline `promo_copilot_pipeline`, 2026-11-11):** 18 datasets green, 0 errors/warnings. Rows: bronze/silver/gold sales and `gold_baseline` 244,920; `silver_promo_calendar`, `gold_promo_net_lift` 34,168; `gold_holiday_index` 42. Expectations: 0 rows dropped (promo calendar 4 rules, sales 2 rules). D1 v2 vs. truth (`src/uc/90_evidence_queries.sql`): WAPE 0.112, bias −3.3%; holiday weeks 0.110.
- **E-0204 Row filter (workspace, 2026-11-16):** a colleague (second user) mapped to `B_NORTH` in `bottler_access`; `current_user()` returned their own email; `gold_promo_roi` → `B_NORTH` 16,561 only (`B_SOUTH` 17,348 hidden); `gold_sales_weekly` → `B_NORTH` 122,460 only (half of 244,920) — PASS.

## Phase 03 — ML + ROI (VERIFIED)
- **E-0301 (sandbox, D3 actual ROI, `src/lakeflow/04_roi.sql`):** first version counted every sister shortfall vs. baseline as cannibalization → 2.4× the true amount, ROI far too low. Revised: subtract the noise floor from weeks with no same-brand promo → 0.60× truth. 40% profitable (truth 35%); ROI sign agrees with truth on 63%; planted holiday promos flagged as losing 58% (69% from year 2).
- **E-0302 (sandbox, D2, `notebooks/03_train_lift_models.py`):** time-based split (train weeks 9–104, validation 105–117, test 118–156). LightGBM beat log-log and naïve: lift WAPE 0.192 vs. 0.250 vs. 0.463, ROI sign accuracy 0.710 vs. 0.654 vs. 0.528; versus true lift 0.122 vs. 0.169. Thin history (<3 past promos): 0.160 vs. 0.248, so no fallback routing (D2).
- **E-0303 (workspace, 2026-11-12 12:16 PM PT):** pipeline with `04_roi.sql` built `gold_promo_roi` (33,909 promos). Notebook `03_train_lift_models.py`, MLflow run `3129d997d351409da8525e1cbd801e82`:

| Model | Lift WAPE | Bias | ROI sign accuracy |
|---|---|---|---|
| Naïve | 0.466 | +9.4% | 0.529 |
| Log-log | 0.254 | +6.7% | 0.651 |
| **LightGBM** (166 rounds) | **0.202** | +5.9% | **0.706** |

Champion rule → `lift_lgbm` v1 `@champion`, `lift_loglog` v1 `@challenger` (registered in `serverless_stable_lsb_catalog.promo_copilot`). Top drivers (gain): discount 61%, retailer 10%, mechanic 9%, pack 8%, display 4%.
Actual ROI by pack (`90_evidence_queries.sql` #4): all promos 40.7% profitable, median ROI −0.13, incremental profit −$1.29M on $13.0M trade spend · 20oz 45.6% · 6-pack minis 45.2% · 2L 39.0% · 12-pack 37.2% · water 24-pack 9.9% (synthetic).
- **Status:** PASS — **VERIFIED**.

## Phase 04 — Lakebase (VERIFIED; copy-back to Delta not built)
- **E-0401 (workspace, 2026-11-12 23:23 UTC):** Lakebase project `promo-copilot` (Postgres 17, production branch, scale to zero). `src/lakebase/02_scenario_tables.sql` ran 11/11 statements: schema, `promo_scenario`, `promo_scenario_line` (saved prediction + model version), `scenario_status_history`, row-level security policy, indexes; smoke row returned (B_NORTH, draft, version 1). Note: the table owner bypasses RLS, so isolation is tested separately (E-0402).
- **E-0402 RLS isolation (workspace, 2026-11-12):** attempt 1 FAIL — as Laura, `B_SOUTH` saw 1 row even with `FORCE`; cause: her role has `rolbypassrls = t`. Attempt 2 as ordinary role `rls_tester` (no bypass, SELECT only): `B_SOUTH` sees **0**, `B_NORTH` sees **1** — PASS. The app's service principal must be a non-bypass role.

## Phase 05 — Databricks App (VERIFIED)
- **E-0501 (workspace, 2026-11-13 2:02 PM PT):** app `promo-planner` deployed from git (`main` @ `374729b`, path `app`, deployment `01f1dfade9371e4e9c70a78a69950caf`, SUCCEEDED, RUNNING) with a Lakebase branch, SQL warehouse `1e9f679de62b35cc` and serving endpoint `promo-lift-champion`. Hero flow run in the browser: score → lift, ROI, trade spend → save → row in Saved scenarios (`lift_lgbm` v1). Saved row: scenario `6991e083-1aae-4232-bc01-442242771807`, B_NORTH, grocery, "Classic Cola Regular 20oz 20% off", draft, v1, 2026-11-13 22:00:02 UTC.
  **Model serving:** `promo-lift-champion` serves `lift_lgbm` v1 (`@champion`, scale-to-zero); 20% + display → ≈2.0× lift, 40% + display + feature → ≈5.5×. The app sends the 12 trained features; ROI uses the notebook formula and per-pack rates from `serving_config.json`. First deploy returned HTTP 502; causes and fixes: `BUILD_LOG.md` S008–S009.
  **Limitations:** cluster (2), recent promos (2) and holiday flag (0) are fixed defaults; mechanic fixed to `tpr`; baseline averages weeks 141–156. The app runs as a service principal mapped to all bottlers (`BOTTLER_ID=*`): no per-user separation.
- **Status:** VERIFIED.

## Phase 06 — Genie (VERIFIED)
- **E-0601 (workspace, 2026-11-13 2:30 PM PT):** Genie space `01f1dfaeb33b1d869fd5c35991cd1ff5` (warehouse `1e9f679de62b35cc`) over `gold_promo_roi`, `gold_promo_net_lift`, `gold_sales_weekly`, `gold_baseline`, `gold_holiday_index`; one text instruction, 6 example SQLs, 6 benchmarks, each SQL run first (D5).
  Benchmark run 1 (`01f1dfaedef51e8a8efcfe8ca5c89496`): 1 GOOD, 2 NEEDS_REVIEW, 3 BAD. Logic matched in all six; verdicts came from no `ROUND`, one share as a percent and extra `IS NOT NULL` filters, so I added formatting conventions. Run 2 (`01f1dfaf1cb91b1db8eccf0870c7257b`): 6/6 GOOD. Five unseen questions matched my own SQL.
  **Limitations:** benchmarks equal the example questions (weak generalization test); answers run as the asking user, so the row filter applies; no `gold_approved_promo_plan` yet, so no planned-vs-actual answers.
- **Status:** VERIFIED.

## Phase 07 — End-to-end (VERIFIED)
- **E-0701 (workspace, 2026-11-13 3:30 PM PT):** hero = Classic Cola Regular 12-pack, 40% off, display + feature, 1 week, holiday (planted `losing_holiday`, 354 events). **Truth** (`truth_promo_roi`): 100% lose, median ROI −56%, median trade spend $796. `gold_promo_roi` (estimated from sales): 62% lose, median −4%. **Model + ROI** (endpoint, notebook formula, app inputs): lift ×5.5, ROI −22%, spend $731; holiday flag on: ×7.2–7.7, ROI −15% to −16%; measured lift ×6.7. **Genie:** worst brand + pack on holiday promos → Pure Spring Water 24pk; "Classic Cola 12-pack … holidays" first returned 0 (pack is stored as `12pk_can`); after adding column values to the instruction: 354 promos, 61.9% lost money, matches; benchmark run `01f1dfba171317cab40113a51f155338` 6/6. **App:** Laura's UI run with these inputs matched the expected lift (+451%), ROI (−22%) and spend; save shown in E-0501. **Limits:** sign right everywhere, loss size understated (−15…−22% vs. true −56%); app has no holiday input.
- **E-0702 (workspace, 2026-11-16):** `src/uc/90_evidence_queries.sql` #5 on `gold_promo_roi`, three fiscal years (33,909 promos). Trade spend $13.05M (≈$4.3M a year); $7.42M (56.9%) on promos that lost money, rising from 50% (2024) to 60% (2025, 2026); net incremental profit −$1.29M (−$9.9 per $100); losers lost $3.18M, winners earned $1.89M. Generator truth (`truth_promo_roi`): −$1.98M on $13.49M, 62% on losers, so measured figures are conservative. Basis for D6.

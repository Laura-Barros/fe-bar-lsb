# Phase 02 evidence — Lakeflow + Unity Catalog

Status: `VERIFIED` — workspace pipeline run 2026-11-11 (E-0203); row-filter user test pending (E-0204).

## E-0201 — Pipeline SQL logic test (sandbox, not your workspace)
- **Rubric:** Product — Lakeflow ingest, Unity Catalog governance.
- **Run:** 2026-11-11, silver + gold SQL from `src/lakeflow/` executed on seed-42 generator output in a code sandbox (DuckDB; row filters and expectations not exercised).
- **Observed:** silver_sales_weekly 244,920 · silver_promo_calendar 34,117 · gold_sales_weekly 244,920 · gold_baseline 244,920 · gold_promo_net_lift 34,117. Bug found and fixed: empty CSV `offer_price` failed CAST → `TRY_CAST(NULLIF(...))`.
- **Status:** PASS (sandbox) — not VERIFIED.

## E-0202 — D1 baseline vs. true baseline (sandbox)
Weeks 65–157, true baseline > 0. WAPE, lower is better.

| Week type | Rows | 8-week rolling avg | D1 as specified (LY × trend) | Rolling avg × LY holiday index |
|---|---|---|---|---|
| Non-holiday | 118,679 | 0.112 | 0.194 | 0.112 |
| Holiday | 19,512 | 0.239 | 0.250 | **0.110** |
| All | 138,191 | 0.133 | 0.204 | **0.112** |

Promo gross lift vs. true incremental volume (20,573 promos): LY × trend 0.139 · rolling avg 0.123 · rolling avg × holiday index **0.110** (holiday promos 0.087).

- **Finding:** D1 as specified is less accurate than both alternatives. A single LY week plus a ratio of two noisy 13-week windows adds error; only holiday spikes need last year's information.
- **Decision (Laura, 2026-11-11):** option A — switch D1 to 8-week clean average × last year's holiday index (`decisions/D1_baseline.md` v2).
- **Re-test with v2 SQL:** weekly WAPE 0.112 (normal weeks 0.112, holiday weeks 0.110), bias −3.0%; promo gross lift WAPE 0.110 on 20,573 promos; baseline methods: rolling8 209,866 · ×holiday index 21,840 · no LY index 10,920 · no history 2,294 rows.
- **Status:** PASS (sandbox).

## E-0203 — Workspace pipeline run
- **Environment / run:** Laura's workspace, ETL pipeline `promo_copilot_pipeline`, serverless, target `serverless_stable_lsb_catalog.promo_copilot`, source `src/lakeflow/01_bronze.sql`, `02_silver.sql`, `03_gold.sql`; 2026-11-11.
- **Pipeline graph:** 18 datasets, all green, 0 errors / 0 warnings (screenshot). 7 bronze streaming tables, 6 silver and 5 gold materialized views (incl. private `sales_clean`).
- **Row counts (SQL editor, `src/uc/90_evidence_queries.sql` #1):**

| Table | Rows |
|---|---|
| bronze_sales_weekly / silver_sales_weekly / gold_sales_weekly / gold_baseline | 244,920 |
| silver_promo_calendar / gold_promo_net_lift | 34,168 |
| gold_holiday_index | 42 |

- **Expectations:** silver_promo_calendar 34,168 written, 0 dropped (4 expectations); silver_sales_weekly 244,920 written, 0 dropped (2 expectations); no failures on any table. Expected: the generator produces clean data, so the rules prove the gate exists rather than catch errors.
- **D1 v2 vs. true baseline (query #2, weeks 65+):** all 138,190 rows WAPE **0.112**, bias −3.3%; normal weeks (rolling8) 0.112; holiday weeks (×holiday index) **0.110**. Matches the sandbox (E-0202).
- **Note:** 34,168 promos vs. 34,117 in the sandbox — the workspace generator draws differ slightly by library version (see E-0102); all row counts are consistent within the workspace run.
- **Status:** PASS — **VERIFIED**.

## E-0204 — Bottler row filter test
- **Steps:** map a second user to `B_NORTH` in `bottler_access`; query `gold_sales_weekly` as that user.
- **Observed:** `PENDING` (before the demo)

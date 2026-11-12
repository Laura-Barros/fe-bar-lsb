# Validation and test log

| ID | Date / run | Phase | Steps | Expected | Observed | Status | Evidence |
|---|---|---|---|---|---|---|---|
| T-0101 | 2026-11-11 sandbox, original config | 01 | Run all generator cells | 10/10 checks | 7/10 (7.9% profitable, 15.7% capped, 2.32% reduction-capped) | FAIL | journal S002 |
| T-0102 | 2026-11-11 20:44 UTC sandbox, tuned config | 01 | Same, tuned `config.yaml` | 10/10 checks | 10/10, 16.4 s | PASS | E-0101 |
| T-0103 | 2026-11-11 12:59 PT workspace | 01 | Run on serverless with Volumes | 244,920 rows, 10/10 checks | 244,920 rows; 7,427,155 unit cases; checks not pasted | PARTIAL | E-0102 |
| T-0201 | 2026-11-11 sandbox (DuckDB) | 02 | Silver + gold SQL on seed-42 output | Row counts match source | All match; offer_price CAST bug found and fixed | PASS | E-0201 |
| T-0202 | 2026-11-11 sandbox | 02 | D1 baseline vs true baseline | D1 beats 8-week average | D1 WAPE 0.204 vs 0.133 (worse); alt 0.112 | FAIL | E-0202 |
| T-0203 | 2026-11-11 sandbox | 02 | D1 v2 SQL vs true baseline | Beats v1 and rolling avg | WAPE 0.112 (v1 0.204); promo lift 0.110 | PASS | E-0202 |
| T-0204 | 2026-11-11 workspace pipeline | 02 | Run ETL pipeline (3 SQL files) | All datasets build, 0 errors | 18 green; 244,920 sales; 34,168 promos; 0 dropped | PASS | E-0203 |
| T-0205 | 2026-11-11 workspace SQL | 02 | D1 v2 vs true baseline | WAPE ≈ 0.11 | 0.112 all; 0.110 holiday | PASS | E-0203 |
| T-0206 | — | 02 | Row filter as second user | Only B_NORTH rows | PENDING | NOT_RUN | E-0204 |
| T-0104 | 2026-11-11 sandbox | 01 | Refactored generator (`src/generation/` + thin notebook) vs original notebook, seed 42 | Identical output | 16/16 CSVs identical; 10/10 checks | PASS | journal S004 |

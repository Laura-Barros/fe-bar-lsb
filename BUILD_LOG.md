# BUILD_LOG.md — plan, coverage, tests, journal

Process (adapted from a colleague's FE Bar kit): plan → build → test → record proof in `EVIDENCE.md` → update this file → commit. No status is `VERIFIED` without a workspace run.

## Phases and rubric coverage
| Phase | FE Bar requirement | Built in | Status | Evidence |
|---|---|---|---|---|
| 01 | Raw synthetic dataset | `src/generation/`, `config.yaml` | VERIFIED | E-0102 |
| 02 | Lakeflow ingest | `src/lakeflow/` | VERIFIED | E-0203 |
| 02 | Unity Catalog governance | `src/uc/`, row filter | IN_PROGRESS | E-0203, E-0204 |
| 03 | ML / Gen AI | D2 models, `promo_roi()` | VERIFIED | E-0303 |
| 04 | Lakebase serving | D4 scenarios | VERIFIED | E-0401, E-0402 |
| 05 | Databricks App | Promo Planner | IN_PROGRESS | E-0501 |
| 06 | Genie Agent | Space over gold | NOT_STARTED | — |
| 07 | End-to-end test | hero scenario | NOT_STARTED | — |
| 08 | Deck + roleplay | deck PDF | NOT_STARTED | — |

## Test log
| ID | Date | Test | Result |
|---|---|---|---|
| T-0101 | 11-11 sandbox | Generator, first config | FAIL 7/10 |
| T-0102 | 11-11 sandbox | Generator, tuned config | PASS 10/10 |
| T-0103 | 11-11 workspace | Generator run | PASS 10/10 (E-0102) |
| T-0104 | 11-11 sandbox | Refactor vs. original, same seed | PASS 16/16 files identical |
| T-0201 | 11-11 sandbox | Silver/gold SQL | PASS after CAST fix |
| T-0202 | 11-11 sandbox | D1 v1 vs. truth | FAIL (0.204 vs. 0.133) → v2 |
| T-0203 | 11-11 sandbox | D1 v2 vs. truth | PASS 0.112 |
| T-0204 | 11-11 workspace | Pipeline run | PASS 18/18, 0 dropped |
| T-0205 | 11-11 workspace | D1 v2 vs. truth | PASS 0.112 |
| T-0206 | — | Row filter, second user | NOT_RUN |
| T-0301 | 11-12 sandbox | D3 actual ROI v1 vs. truth | FAIL (cannibalization 2.4×) → noise-floor fix |
| T-0302 | 11-12 sandbox | D3 actual ROI v2 | PASS (0.60×, sign 63%) |
| T-0303 | 11-12 sandbox | D2 three models on holdout | PASS LightGBM 0.192 / 0.710 |
| T-0304 | 11-12 sandbox | Saved model reload | PASS identical predictions |
| T-0401 | 11-12 workspace | Lakebase tables + smoke row | PASS 11/11 statements |
| T-0402 | 11-12 workspace | RLS as owner (BYPASSRLS) | FAIL south saw 1 |
| T-0403 | 11-12 workspace | RLS as non-bypass role | PASS 0 / 1 |
| T-0305 | 11-12 workspace | Pipeline + training + UC registration | PASS LightGBM 0.202 / 0.706, v1 @champion |

## Open issues
| ID | Issue | Next action |
|---|---|---|
| Q-001 | Detailed scoring rubric not published | Ask in #fe-specialization |
| Q-002 | Lakebase, Apps, Genie, Serving not yet confirmed | Check at Phase 03–04 start |
| Q-004 | Repo size vs. 90K scorer limit | Consolidated docs 11-11; keep each new file lean |

## Journal
- **S001 (11-09/10, planning):** chose Promo Lift & ROI Copilot for CONA's TPO priority; decided D1–D4. Removed competitor adjustment from D1 (kept as production note).
- **S002 (11-11, data):** fictional catalog, 157 weeks incl. week 53; first run failed 3 checks, tuned economics, 10/10.
- **S003 (11-11, Lakeflow + UC):** SQL pipeline with expectations and row filter; sandbox test found a CAST bug; D1 v1 lost to simpler baselines on truth, Laura chose v2; workspace pipeline 18/18 green.
- **S007 (11-12, Phase 05):** trimmed generator modules and training notebook (~2K saved); wrote Streamlit app with Lakebase resource; hero flow: score → save → list.
- **S008 (11-13, Phase 05 deploy):** deployed app returned "App not available" (502). Fixed in order: hard-coded Streamlit port 8501 removed from `app.yaml`; Lakebase connection now uses an OAuth token from `/api/2.0/postgres/credentials` (empty password failed; preinstalled SDK 0.33 lacked the postgres API, so SDK floor set to >=0.60); `WAREHOUSE_ID` mapped from the `sql-warehouse` resource; app service principal granted `USE CATALOG`/`USE SCHEMA`/`SELECT`. Score promo then returned NULL because the gold-table row filter hides all rows from a principal not in `bottler_access` (service principal must be mapped to `*`).
- **S006 (11-12, Phase 04):** Lakebase project, scenario tables, RLS. First isolation test failed because the owner role bypasses RLS; re-tested as an ordinary role and passed.
- **S005 (11-12, Phase 03):** `promo_roi()` UC function; cannibalization measurement overstated 2.4× in testing, revised with a noise floor; LightGBM beat log-log and naïve on lift and ROI sign accuracy; thin-history fallback dropped after testing. Fixed a SQL window-in-aggregate error, a pandas column clash and a categorical-input mismatch for the served model.
- **S004 (11-11, refactor + size):** generator split into `src/generation/` (identical output); docs consolidated into `DECISIONS.md`, `EVIDENCE.md`, `BUILD_LOG.md` to stay within the scorer's 90K-character read limit; talking points and long specs moved to the deck.

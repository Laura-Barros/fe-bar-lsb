# BUILD_LOG.md — plan, coverage, tests, journal

Process (adapted from a colleague's FE Bar kit): plan → build → test → record proof in `EVIDENCE.md` → update this file → commit. No status is `VERIFIED` without a workspace run.

## Phases and rubric coverage
| Phase | FE Bar requirement | Built in | Status | Evidence |
|---|---|---|---|---|
| 01 | Raw synthetic dataset | `src/generation/`, `config.yaml` | VERIFIED | E-0102 |
| 02 | Lakeflow ingest | `src/lakeflow/` | VERIFIED | E-0203 |
| 02 | Unity Catalog governance | `src/uc/`, row filter | VERIFIED | E-0203, E-0204 |
| 03 | ML / Gen AI | D2 models, `promo_roi()` | VERIFIED | E-0303 |
| 04 | Lakebase serving | D4 scenarios | VERIFIED | E-0401, E-0402 |
| 05 | Databricks App | Promo Planner | VERIFIED | E-0501 |
| 06 | Genie Agent | Space over gold, D5 | VERIFIED | E-0601 |
| 07 | End-to-end test | hero scenario | VERIFIED | E-0701 |
| 08 | Deck + roleplay | executive deck v2 and talking points (kept outside the repo) | IN_PROGRESS | — |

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
| T-0206 | 11-16 workspace | Row filter, second user (B_NORTH) | PASS (16,561 promos, 122,460 sales rows, no B_SOUTH) |
| T-0301 | 11-12 sandbox | D3 actual ROI v1 vs. truth | FAIL (cannibalization 2.4×) → noise-floor fix |
| T-0302 | 11-12 sandbox | D3 actual ROI v2 | PASS (0.60×, sign 63%) |
| T-0303 | 11-12 sandbox | D2 three models on holdout | PASS LightGBM 0.192 / 0.710 |
| T-0304 | 11-12 sandbox | Saved model reload | PASS identical predictions |
| T-0701 | 11-13 workspace | Hero chain: truth vs. data vs. model vs. Genie | PASS on sign (true −56%, data −4%, model −15…−22%) |
| T-0702 | 11-13 workspace | Genie question on "12-pack" | FAIL (0 rows, pack is `12pk_can`) → column values added → PASS (354, 61.9%) |
| T-0401 | 11-12 workspace | Lakebase tables + smoke row | PASS 11/11 statements |
| T-0402 | 11-12 workspace | RLS as owner (BYPASSRLS) | FAIL south saw 1 |
| T-0403 | 11-12 workspace | RLS as non-bypass role | PASS 0 / 1 |
| T-0305 | 11-12 workspace | Pipeline + training + UC registration | PASS LightGBM 0.202 / 0.706, v1 @champion |

## Open issues
| ID | Issue | Next action |
|---|---|---|
| Q-001 | Detailed scoring rubric not published | Ask in #fe-specialization |
| Q-004 | Repo ~98.4K characters vs. 90K scorer limit (11-16) | Trim options costed; ask whether going over drops or truncates files; cuts on hold |
| Q-005 | How the FE Bar is submitted | Ask FE Bar contact with Q-004 |

## Journal
- **S001 (11-09/10, planning):** chose Promo Lift & ROI Copilot for CONA's TPO priority; decided D1–D4. Removed competitor adjustment from D1 (kept as production note).
- **S002 (11-11, data):** fictional catalog, 157 weeks incl. week 53; first run failed 3 checks, tuned economics, 10/10.
- **S003 (11-11, Lakeflow + UC):** SQL pipeline with expectations and row filter; sandbox test found a CAST bug; D1 v1 lost to simpler baselines on truth, Laura chose v2; workspace pipeline 18/18 green.
- **S007 (11-12, Phase 05):** trimmed generator modules and training notebook (~2K saved); wrote Streamlit app with Lakebase resource; hero flow: score → save → list.
- **S008 (11-13, Phase 05 deploy):** deployed app returned "App not available" (502). Fixed in order: hard-coded port 8501 in `app.yaml`; empty Lakebase password (now an OAuth token via REST, SDK floor >=0.60); `WAREHOUSE_ID` mapped from the SQL warehouse resource; app service principal granted UC read access; `NULL` scores because the gold-table row filter hid all rows from the service principal (mapped to `*` in `bottler_access`); Save button never ran because it sat inside the Score branch (result now in `st.session_state`). Friendly messages added for empty or failed queries.
- **S009 (11-13, Phase 05 model):** app used a placeholder lift formula while saving rows as `lift_lgbm`. Created serving endpoint `promo-lift-champion` (`lift_lgbm` v1, scale-to-zero), attached it to the app, and rewired scoring to call it with the notebook's smearing and per-pack ROI terms. Updating app resources cleared its git link; restored it and redeployed from git (`374729b`). Commits from this session were first authored under a different identity and rewritten to the repo's `Laura-Barros` author before the final push.
- **S010 (11-13, Phase 06):** built the Genie space (five gold tables, instruction, six validated example SQLs and benchmarks). First benchmark run scored 1 GOOD, 2 NEEDS_REVIEW, 3 BAD, all from rounding, percent-vs-fraction and extra NULL filters, not logic; added formatting conventions to the instruction and re-ran: 6/6 GOOD. Five unseen questions matched independent SQL. Evidence file trimmed to stay under 9,000 characters (8,913).
- **S011 (11-13, Phase 07):** ran the hero scenario (planted losing-holiday promo) through data, model, ROI and Genie. Found Genie searching `'12-pack'` instead of `12pk_can`, returned 0 rows; fixed in the space instruction, benchmarks still 6/6. Model and data agree on the sign but understate the loss (−15…−22% and −4% vs. true −56%). Removed a duplicate SQL file, a scratch notebook, the rubric copy and the stock `.gitignore` to reduce repo size (still ~97K characters vs. the 90K limit; decision on further cuts held). Deleted the temporary workspace copy `promo-planner-src`. App UI check with the hero inputs matched the expected values.
- **S012 (11-16, Phase 02):** second-user row-filter test run by a colleague mapped to `B_NORTH`: sees only `B_NORTH` in `gold_promo_roi` and `gold_sales_weekly`. Test mapping row removed from `bottler_access`.
- **S013 (11-16, Phase 08):** built a 12-slide deck on the Databricks Corporate template (validator 0 issues; retitled the hero slide from "do not run it" to "predicts a loss" because the data-derived ROI is only −4%) and a talking-points file with hard questions and a "do not claim" list; PDF, deck and notes stay outside the repo. The template ID in the Slides skill was stale, so a colleague-owned builder copy was used. Deck review and roleplay still open.
- **S014 (11-16, pre-submission audit):** D5 approved; README run steps extended to the app and Genie; app's lack of per-user separation stated in E-0501; Phase 04 heading and D4 corrected (copy-back to Delta is not built); colleague name removed from the docs. Deck not required for this phase.
- **S015 (11-16, FE Bar evaluation feedback):** Industry and Customer Skills were rated Below (Product Exceeds, Build + AI Mindset Meets). Industry: no executive owned the metrics, so D6 names the VP of RGM and the CFO (fictional, assumed scorecards) and ties payback rate, trade-spend ROI and spend at risk to them (E-0702: 57% of $13.0M on promos that lost money); README reframed. Customer Skills: deck rebuilt as 9 executive slides (case, owners, dollars by pack, hero case, governance, next step) plus an appendix holding model error and Genie benchmark detail.
- **S006 (11-12, Phase 04):** Lakebase project, scenario tables, RLS. First isolation test failed because the owner role bypasses RLS; re-tested as an ordinary role and passed.
- **S005 (11-12, Phase 03):** `promo_roi()` UC function; cannibalization measurement overstated 2.4× in testing, revised with a noise floor; LightGBM beat log-log and naïve on lift and ROI sign accuracy; thin-history fallback dropped after testing. Fixed a SQL window-in-aggregate error, a pandas column clash and a categorical-input mismatch for the served model.
- **S004 (11-11, refactor + size):** generator split into `src/generation/` (identical output); docs consolidated into `DECISIONS.md`, `EVIDENCE.md`, `BUILD_LOG.md` to stay within the scorer's 90K-character read limit; talking points and long specs moved to the deck.

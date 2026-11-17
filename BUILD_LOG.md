# BUILD_LOG.md — plan, coverage, tests, journal

Process: plan → build → test → record proof in `EVIDENCE.md` → update this file → commit. Rules: `VERIFIED` only with a real workspace run in `EVIDENCE.md`; material trade-offs go in `DECISIONS.md` and nothing is approved unless Laura decided it; every figure is synthetic and projected value stays separate from measured results; no secrets in code, logs or screenshots; scorer limits are 30 files, 9,000 characters per file and 90,000 total, and deck material stays out of the repo.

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
| T-0101–0103 | 11-11 | Generator: first config, tuned config, workspace run | FAIL 7/10 → PASS 10/10 (E-0102) |
| T-0104 | 11-11 sandbox | Refactor vs. original, same seed | PASS 16/16 files identical |
| T-0201 | 11-11 sandbox | Silver/gold SQL | PASS after CAST fix |
| T-0202–0205 | 11-11 | D1 vs. truth; pipeline run | v1 FAIL (0.204 vs. 0.133) → v2 PASS 0.112; pipeline 18/18, 0 dropped |
| T-0206 | 11-16 workspace | Row filter, second user (B_NORTH) | PASS (16,561 promos, 122,460 sales rows, no B_SOUTH) |
| T-0301–0302 | 11-12 sandbox | D3 actual ROI vs. truth | v1 FAIL (cannibalization 2.4×) → noise floor PASS (0.60×, sign 63%) |
| T-0303–0305 | 11-12 | D2 models on holdout; model reload; workspace training | PASS LightGBM 0.192 → 0.202 / 0.706, v1 @champion, identical reload |
| T-0401–0403 | 11-12 workspace | Lakebase tables; RLS as owner and as non-bypass role | PASS 11/11; owner FAIL (saw 1); non-bypass PASS 0 / 1 |
| T-0701 | 11-13 workspace | Hero chain: truth vs. data vs. model vs. Genie | PASS on sign (true −56%, data −4%, model −15…−22%) |
| T-0702 | 11-13 workspace | Genie question on "12-pack" | FAIL (0 rows, pack is `12pk_can`) → column values added → PASS (354, 61.9%) |

## Open issues
| ID | Issue | Next action |
|---|---|---|
| Q-001 | Detailed scoring rubric not published | Ask in #fe-specialization |
| Q-004 | Repo over the 90K-character scorer total | Tier 1 trims done 11-16; ask whether going over drops or truncates files |
| Q-005 | How the FE Bar is submitted | Ask FE Bar contact with Q-004 |
| Q-006 | VP-level scorecards are not public | Confirm the RGM and CFO measures with the customer in discovery |

## AI tools used
Laura built the workspace assets (pipeline, notebooks, tables, model, app, Genie space) with two AI assistants: Genie Code inside Databricks and Claude Code (via Isaac) from the terminal. Where they multiplied effort: Claude Code read the app logs and found six causes behind the 502 in one pass, ran each Genie benchmark, hero-chain and row-filter check against independent SQL and the generator's ground truth (which found the `12pk_can` bug and the understated loss), and kept evidence, decisions and deck consistent with the live objects. Laura made the calls that mattered (D1 v2 over v1, D5, the trade-offs in `DECISIONS.md`), and no AI output was marked `VERIFIED` without a check against truth or independent SQL.

## Journal
- **S001 (11-09/10, planning):** chose Promo Lift & ROI Copilot for CONA's TPO priority; decided D1–D4; removed competitor adjustment from D1 (production note).
- **S002 (11-11, data):** fictional catalog, 157 weeks incl. week 53; first run failed 3 checks, tuned economics, 10/10.
- **S003 (11-11, Lakeflow + UC):** SQL pipeline with expectations and row filter; sandbox found a CAST bug; D1 v1 lost to simpler baselines on truth, Laura chose v2; workspace pipeline 18/18.
- **S004 (11-11, refactor + size):** generator split into `src/generation/` (identical output); docs consolidated for the 90K read limit.
- **S005 (11-12, Phase 03):** `promo_roi()` UC function; cannibalization overstated 2.4× in testing, fixed with a noise floor; LightGBM beat log-log and naïve; thin-history fallback dropped. Fixed a window-in-aggregate SQL error, a pandas column clash and a categorical-input mismatch.
- **S006 (11-12, Phase 04):** Lakebase project, scenario tables, RLS; first isolation test failed because the owner role bypasses RLS, then passed as an ordinary role.
- **S007 (11-12, Phase 05):** trimmed generator modules and notebook; wrote the Streamlit app with a Lakebase resource.
- **S008 (11-13, app deploy):** "App not available" (502). Fixed in order: hard-coded port 8501; empty Lakebase password (OAuth token via REST, SDK floor >=0.60); `WAREHOUSE_ID` mapping; UC read grants for the app principal; `NULL` scores because the row filter hid all rows from that principal (mapped to `*`); Save button nested in the Score branch (now `st.session_state`); friendly empty/failed query messages.
- **S009 (11-13, app model):** the app used a placeholder lift formula; created endpoint `promo-lift-champion` (`lift_lgbm` v1, scale-to-zero) and rewired scoring with the notebook's smearing and per-pack ROI terms. Updating app resources cleared its git link; restored and redeployed (`374729b`). Early commits had a wrong author and were rewritten to `Laura-Barros`.
- **S010 (11-13, Phase 06):** Genie space over five gold tables with six validated example SQLs and benchmarks; first run 1 GOOD / 2 NEEDS_REVIEW / 3 BAD from rounding, percent-vs-fraction and extra NULL filters, not logic; conventions added: 6/6.
- **S011 (11-13, Phase 07):** hero scenario through data, model, ROI and Genie; Genie searched '12-pack' instead of `12pk_can` (0 rows), fixed in the instruction; model and data agree on the sign but understate the loss. Removed duplicate and scratch files and the temporary workspace copy `promo-planner-src`; app UI check matched.
- **S012 (11-16, Phase 02):** second-user row-filter test: a colleague mapped to `B_NORTH` sees only `B_NORTH`; test row removed.
- **S013 (11-16, deck):** first deck built on the Databricks template (the Slides skill's template ID was stale, so a colleague's builder copy was used); superseded by S015.
- **S014 (11-16, audit):** D5 approved; README run steps extended; app's single identity stated in E-0501; Phase 04 heading and D4 corrected (copy-back to Delta not built); colleague name removed.
- **S015 (11-16, FE Bar feedback):** Industry and Customer Skills rated Below (Product Exceeds, Build + AI Mindset Meets). Added D6 (VP of RGM and CFO, assumed scorecards) and E-0702 (57% of $13.0M on promos that lost money); README reframed; deck rebuilt as 9 executive slides plus an appendix with the engineering detail.
- **S016 (11-16, size):** Tier 1 trims: journal and test log condensed; `AGENTS.md` and `SYNTHETIC_DATA.md` folded into this file and the README; AI tools section added.
- **S017 (11-17, FE Bar feedback, Industry/Customer exceed):** replaced assumed scorecards with public bottler bonus-plan metrics and RGM levers (sources in the README, each checked in the primary document; two sources that block automated access were left out), added the benchmark against the EY/POI study, per-case and share-of-revenue figures (E-0702, query #6) and a pilot-to-program roadmap.

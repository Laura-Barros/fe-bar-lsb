# Plan, rubric coverage and open issues

Merged from the starter kit's IMPLEMENTATION_PLAN, RUBRIC_COVERAGE and OPEN_ISSUES to save file count. Status values: `NOT_STARTED` / `IN_PROGRESS` / `VERIFIED` (needs a run in your workspace + evidence ID) / `BLOCKED`.

## Phases
| Phase | Goal | Gate | Evidence | Status |
|---|---|---|---|---|
| 00 | Rubric, environment, decisions D1–D4 | Workspace capabilities confirmed | PHASE_00 | IN_PROGRESS |
| 01 | Seeded synthetic data + truth | 10 validation checks pass in workspace | PHASE_01 | IN_PROGRESS (run done, checks pending) |
| 02 | Lakeflow bronze/silver/gold + UC | Pipeline run, expectations, row filters | PHASE_02 | VERIFIED (row-filter user test pending) |
| 03 | D1 baseline, D2 models, D3 `promo_roi()` | Holdout metrics vs naïve + truth | PHASE_03 | NOT_STARTED |
| 04 | Lakebase scenarios + copy-back (D4) | Optimistic lock, idempotent merge, RLS | PHASE_04 | NOT_STARTED |
| 05 | Databricks App (Promo Planner) | Build → score → save → approve | PHASE_05 | NOT_STARTED |
| 06 | Genie space | Tested questions match SQL | PHASE_06 | NOT_STARTED |
| 07 | End-to-end smoke + hardening | Hero scenario end to end | PHASE_07 | NOT_STARTED |
| 08 | Deck + roleplay | Rehearsed both personas | PHASE_08 | NOT_STARTED |

**Must have:** the vertical slice above. **Stretch:** AI/BI dashboard, Bayesian v2. **Excluded:** competitor data, CDC, full P&L.

## Rubric coverage
| ID | Domain | Requirement (FE Bar FAQ) | Implementation | Acceptance test | Evidence | Status |
|---|---|---|---|---|---|---|
| P-01 | Product | Lakeflow ingests raw synthetic data | `src/lakeflow/` pipeline | Pipeline run + row counts | E-0203 | VERIFIED |
| P-02 | Product | Unity Catalog governs it | Row filters, tags, `promo_roi()` | Two-bottler access test | E-0203, E-0204 | IN_PROGRESS |
| P-03 | Product | ML or Gen AI | D2 LightGBM + log-log, SHAP → LLM | Holdout WAPE + ROI sign accuracy | — | NOT_STARTED |
| P-04 | Product | Lakebase operational serving | D4 scenario tables | Lock + merge tests | — | NOT_STARTED |
| P-05 | Product | Genie Agent | Space over gold | Question → SQL checks | — | NOT_STARTED |
| P-06 | Product | Databricks App | Promo Planner | Hero flow | — | NOT_STARTED |
| P-07 | Product | Evidence readable as text | `evidence/`, test log | Files committed | E-0101 | IN_PROGRESS |
| I-01 | Industry | Specific industry problem | CPG bottler trade promotion ROI | D1–D3 + data story | E-0101 | IN_PROGRESS |
| A-01 | Build + AI Mindset | Own decisions and trade-offs | D1–D4, tuning in E-0101 | Decision files + journal | D1–D4 | IN_PROGRESS |
| C-01 | Customer Skills | Value story for both personas | Deck + DECK_NOTES | Roleplay ≥ 75% | — | NOT_STARTED |

## Open issues
| ID | Issue | Next action | Status |
|---|---|---|---|
| Q-001 | Detailed scoring rubric not published | Ask in #fe-specialization; keep FAQ excerpts | OPEN |
| Q-002 | Workspace capabilities (Lakebase, Apps, Genie, serving) unconfirmed | Phase 00 inventory | OPEN |
| Q-003 | Workspace generator run done; cell 10 checks not yet recorded | Paste cell 10 table into E-0102 | OPEN |
| Q-004 | Repo ~99K with Phase 02 files, over the 90K limit | Split generator into `src/`, trim docs | OPEN |
| Q-005 | D1 baseline less accurate than alternatives (E-0202) | Switched to v2 (8-wk avg × LY holiday index) | CLOSED |

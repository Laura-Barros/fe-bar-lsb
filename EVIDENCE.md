# EVIDENCE.md — run proof, readable as text

Rule: a requirement is `VERIFIED` only with a real workspace run recorded here. Sandbox = code sandbox test before the workspace run. All figures are synthetic.

## Phase 00 — Design
- **E-0001** D1–D4 decided with alternatives (`DECISIONS.md`) — PASS (documentation).
- **E-0002** Workspace has Lakeflow, UC, serverless SQL — VERIFIED via E-0102/E-0203. Lakebase, Apps, Genie, Model Serving — PENDING.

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

## Phase 03–08
PENDING.

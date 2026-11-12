# Build journal

### Session 001 — 2026-11-09/10 — Phase 00 (planning)
- **Goal:** choose a use case aligned to CONA's Trade Promotion Optimization priority.
- **Actions:** selected Promo Lift & ROI Copilot; decided D1 (baseline LY × trend, net of 2-week dip; competitor data excluded), D2 (LightGBM + log-log, multi-buy → effective discount), D3 (GP ROI net of cannibalization, `promo_roi()`), D4 (Lakebase scenarios + Delta, hourly copy-back).
- **AI collaboration:** assistant proposed options and trade-offs; Laura chose and changed several (e.g. removed competitor adjustment, kept a production note instead).
- **Next:** synthetic data generator.

### Session 002 — 2026-11-11 — Phase 01 (synthetic data)
- **Goal:** seeded generator with known true effects.
- **Actions:** scoped catalog (3 fictional brands × Regular/Zero × 4 packs + water control), wrote `config.yaml` and an 11-cell notebook; moved start date to 2024-01-01 to include ISO week 53.
- **Results:** first sandbox run failed 3 checks (7.9% profitable promos, 15.7% at lift cap, 2.3% reduction-capped). Tuned β, COGS, discount range, lift cap and fees; re-run passed 10/10 (E-0101).
- **Decision:** accepted lower price sensitivity and halved COGS as more realistic CSD economics (recorded in `SYNTHETIC_DATA.md`).
- **Open:** workspace run (Q-003), repo size (Q-004).
- **Next:** commit, run in workspace (E-0102), refactor into `src/`, then Lakeflow.

### Session 003 — 2026-11-11 — Phases 01–02 (workspace runs + Lakeflow)
- **Goal:** run the generator in the workspace and build the Lakeflow + UC layer.
- **Actions:** generator run on serverless (244,920 rows); wrote SQL pipeline (7 bronze streaming tables, 6 silver MVs with expectations, gold sales/baseline/net lift with bottler row filter); sandbox test found a CAST bug on empty `offer_price` (fixed with TRY_CAST).
- **Decision:** tested D1 v1 against the true baseline: WAPE 0.204, worse than an 8-week average (0.133). Laura chose option A, D1 v2 = 8-week clean average × last year's holiday index (WAPE 0.112, holiday weeks 0.110). D1 doc updated with the comparison.
- **Results:** workspace pipeline 18/18 green, 0 rows dropped, D1 v2 WAPE 0.112 (E-0203).
- **Open:** row filter test with a second user (E-0204); cell 10 table for E-0102; repo over 90K characters (Q-004).
- **Next:** generator refactor into `src/`, then Phase 03 (models + `promo_roi()`).

### Session 004 — 2026-11-11 — Phase 01 refactor
- **Goal:** cut repo size and make the generator readable as code, not one long notebook.
- **Actions:** moved functions into `src/generation/` (calendar_dims, promos, effects, outputs, shared state); notebook now 6 short cells; docstrings that repeated `SYNTHETIC_DATA.md` removed.
- **Results:** same seed gives identical output, 16/16 CSV files equal, 10/10 checks (T-0104). Saved ~4.5K characters (34.7K → 30.2K).
- **Next:** re-run in workspace, commit; decide further size cuts (Q-004).

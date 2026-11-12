# Agent and build rules — Promo Lift & ROI Copilot

Adapted from a colleague's FE Bar starter kit (Retail Shelf Rescue). Read `requirements/OFFICIAL_RUBRIC.md`, `DECISIONS.md` and `SYNTHETIC_DATA.md` before substantial work.

- **Proof, not claims.** Never mark anything working without a real run recorded in `validation/TEST_LOG.md` and `evidence/`. Use `PENDING` / `BLOCKED` when not verified.
- **Human decisions.** Material trade-offs go in `decisions/` (D1–D4 so far) with approval status; never pretend a decision was approved.
- **Label everything synthetic.** Separate synthetic assumptions, projected value and measured demo results.
- **After every material step update:** `journal/BUILD_JOURNAL.md`, the phase file in `evidence/`, `planning/PLAN.md` (coverage + issues) and `validation/TEST_LOG.md`.
- **Vertical slice first:** generator → Lakeflow → UC → model + ROI → Lakebase scenario → App → Genie, before any stretch work.
- **No secrets** in code, logs or screenshots. Ask before destructive, paid or permission-changing actions.
- **Scorer limits:** max 30 files, 9,000 characters per file, 90,000 total. Keep every file lean; deck-only material lives in `DECK_NOTES.md` (not committed).

# D4 — Scenario storage: Lakebase vs. Delta

**Status:** Decided · **Owner:** Laura Barros · **Depends on:** D2 (predictions saved with each scenario), D3 (`promo_roi()`) · **Feeds into:** the app, Genie (planned vs. actual), D2 retraining

## Context
An RGM analyst drafts a promo calendar in the app, tries what-if versions, saves them and submits them for approval. That means **frequent small writes, instant reads and a status workflow** (draft → submitted → approved). Sales history, model training and Genie need **large analytical reads**. No single store is good at both.

## Decision
**Option C: Lakebase for scenarios, Delta for history and analytics.**
- Draft and what-if scenarios live in **Lakebase** (Postgres).
- History, features, ROI actuals and approved plans live in **Delta gold tables**.
- Lookup data the app needs quickly is copied Delta → Lakebase as **synced tables** (read-only).
- An **hourly job** copies approved scenarios Lakebase → Delta.
- **Bottler row-level security on both sides.**

## Options considered

| Option | Outcome |
|---|---|
| A. Delta only | Rejected. Each save goes through a SQL warehouse (about 1–3 s), many small writes create small files, and concurrent status updates conflict. Also skips the Lakebase stage. |
| B. Lakebase only | Rejected. Postgres isn't built for large scans, model training or Genie over years of history. |
| **C. Lakebase + Delta** | **Chosen.** Each store does what it's good at, and both are governed in Unity Catalog. |
| D. External database (Azure SQL, Cosmos) | Rejected. Outside Unity Catalog, separate access controls, extra pipelines, not Databricks-native. |
| Copy-back by dual write from the app | Rejected. The two stores drift apart if one write fails. |
| Copy-back by CDC / continuous streaming | Deferred to production (see the production note). More than the demo needs. |

## Specification

**1. What lives where**

| Data | Store | Why |
|---|---|---|
| Sales history, promo events, D1 baseline, features, `promo_event_roi` | Delta (gold) | Large scans, training, Genie |
| Scenarios, line items, status, analyst, comments | **Lakebase** | Small transactional reads and writes |
| Product and store master data, latest baseline, historical cannibalization rates, margins | Delta → **synced table** in Lakebase | Fast app lookups without querying the warehouse |
| Approved plans | Lakebase → Delta `gold.approved_promo_plan` | Planned vs. actual in Genie, retraining feedback |

**2. Lakebase tables**
- `promo_scenario`: `scenario_id`, `bottler_id`, `analyst`, `retailer`, `status`, `version`, `created_at`, `updated_at`.
- `promo_scenario_line`: `line_id`, `scenario_id`, product, store cluster, weeks, mechanic, `effective_discount`, `fixed_fees`, plus a **saved copy of the prediction**: `predicted_lift_ratio`, `predicted_cases`, `roi`, `incremental_profit`, `breakeven_lift`, `top_drivers` (JSON), `model_name`, `model_version`, `model_used`.
- `scenario_status_history`: who changed the status, from what to what, and when.
- Status flow: `draft → submitted → approved | rejected`. A `version` column (optimistic locking) stops two analysts overwriting each other's edits.

**3. Saved predictions**
Each line stores what the D2 endpoint returned **at the time**, including the model version. Old scenarios keep showing the numbers the analyst approved, even after the model is retrained. This makes approvals auditable.

**4. Synced tables (Delta → Lakebase)**
Read-only copies of product and store dimensions, the latest baseline, historical cannibalization rates and margins. They refresh after the gold pipeline runs.

**5. Copy-back (Lakebase → Delta)**
- A Lakeflow job runs **hourly**. It reads approved scenarios with `updated_at` after the last run (the watermark) and MERGEs them into `gold.approved_promo_plan` on `scenario_id + version`.
- Safe to rerun: the same scenario and version always produce the same row.
- After promos run, Genie joins `approved_promo_plan` to `promo_event_roi` to answer **"planned vs. actual ROI"**.

**6. Security**
- **Delta:** Unity Catalog row filters on `bottler_id`; margin columns tagged as sensitive (D3).
- **Lakebase:** Postgres **row-level security policies** on `bottler_id`. The app connects with the signed-in user's identity, so it never relies on filtering in app code alone.
- Both policies use the same bottler-to-group mapping.

## Trade-offs accepted
- **Two stores to run.** More moving parts than Delta alone. Accepted because each workload goes to the right store.
- **Genie data on approved plans can be up to 1 hour old.** Fine for planning reviews; CDC removes the lag in production.
- **Two security policies** must stay in sync. Mitigated by one shared bottler-group mapping and a two-user test.
- **Saved predictions go stale on purpose.** A scenario shows the model's numbers at approval time, not today's. Analysts can re-score a draft if needed.
- **Only approved scenarios reach Delta.** Draft history stays in Lakebase in the demo.

## Why this matters to the business
- **Fast planning:** saves and what-ifs respond instantly, so analysts use the tool instead of going back to spreadsheets.
- **Auditable approvals:** every approved promo keeps the numbers and model version it was approved on.
- **Closed loop:** approved plans flow back for planned vs. actual ROI, showing which promos delivered and improving the next model.

## Evidence to commit
- [ ] Lakebase table DDL and row-level security policy, with output visible.
- [ ] App save/load timings (e.g. median save time in ms) compared with a Delta-write test.
- [ ] Sample `promo_scenario_line` rows, including the saved prediction and model version.
- [ ] Copy-back job run output: rows read, merged and skipped; a rerun showing no duplicates.
- [ ] Two-user test: bottler A can't see bottler B's scenarios in the app or in Genie.
- [ ] A Genie answer to "planned vs. actual ROI for approved July promos".

## Production note: CDC (change data capture)
In production, replace the hourly copy-back with **CDC from Lakebase into Delta**:
- **How:** Postgres change events (logical replication) feed a Lakeflow declarative pipeline that applies inserts, updates and deletes to Delta (`AUTO CDC` / `APPLY CHANGES`). Check the current Lakebase-to-Delta sync options in the Databricks docs when building it.
- **What it adds:** near-real-time planned vs. actual in Genie; a **full edit history** of every scenario change; no watermark logic to maintain.
- **When it's worth it:** many bottler analysts planning at the same time, same-day visibility for RGM leadership, or audit requirements covering every edit.
- **Costs:** an always-on pipeline (higher DBU spend than an hourly job), schema changes to manage, and more monitoring.

## Open items
- Confirm the copy-back interval for the demo (hourly by default; a manual trigger is fine for the recording).
- Decide whether rejected scenarios are also copied to Delta for analysis.

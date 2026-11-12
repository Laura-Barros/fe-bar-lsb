# D3 — ROI formula

**Status:** Decided · **Owner:** Laura Barros · **Depends on:** D1 (net lift), D2 (predicted lift) · **Feeds into:** the app, Genie, the Gen AI explanation, D2's ROI sign accuracy, D4 (ROI saved with each scenario)

## Context
D1 and D2 say how many extra cases a promotion adds. D3 turns that into the analyst's decision: **does the promo pay back for the bottler?** The formula must measure profit, not revenue, count the discount paid on volume that would have sold anyway, and not credit volume that just moved between Coca-Cola products.

## Decision
**Gross profit ROI, net of cannibalization (option C):**
1. **Basis:** incremental gross profit, minus the margin lost on sister products.
2. **Cannibalization:** measured from sister products with the D1 baseline (actuals); a historical rate (planned).
3. **Trade spend:** discount on **all** promo-week cases, plus fixed display/feature fees.
4. **Reporting:** **ROI % + incremental profit $ + break-even lift.**

Defined **once** as a Unity Catalog SQL function and reused everywhere.

## Options considered

| Option | Outcome |
|---|---|
| A. Revenue ROI | Rejected. Rewards deep discounts; a promo can grow revenue while losing money. |
| B. Gross profit ROI, no cannibalization | Rejected. Overstates ROI when a promo just moves shoppers between packs (2L takes volume from 12-pack). |
| **C. Gross profit ROI, net of cannibalization** | **Chosen.** Profit for the whole portfolio, specific to RGM, backed by evidence. |
| D. Full P&L | Deferred to production. Needs logistics, slotting and retailer margin data the demo doesn't have. |
| Cannibalization: none / fixed % | Rejected. "None" overstates ROI; a fixed % can't be backed up. |
| ROI % only / $ only | Rejected. % alone ranks a tiny +80% promo above a large +25% one; $ alone hides efficiency. |

## Specification

**1. Formula** (per promo event: store × product × promo weeks)

```
trade_spend    = discount_per_case × total_promo_cases + fixed_fees
incremental_GP = net_incremental_cases × base_margin_per_case
               − cannibalized_cases × sister_margin_per_case
ROI            = (incremental_GP − trade_spend) ÷ trade_spend
incremental_$  = incremental_GP − trade_spend
breakeven_lift = lift_ratio at which ROI = 0
```
- `net_incremental_cases`: **D1** for actual ROI (already net of the 2-week dip); **D2** (`lift_ratio × baseline`) for planned ROI.
- `base_margin_per_case` = regular net price − COGS (synthetic). Extra cases use the **regular** margin, and the discount sits only in trade spend, so **the discount isn't counted twice**.
- `discount_per_case` uses D2's effective discount %, so multi-buys and price cuts are costed the same way.
- `total_promo_cases` = baseline + incremental cases. **The discount is paid on baseline volume too**, the main reason many promos lose money.

**2. Cannibalization**
- **Sister group** = **same brand, all versions and packs**, same store (Classic Cola 12-pack → Classic Cola 2L, 20oz, minis **and** Classic Cola Zero). Other brands and water are outside the group. Volumes are in unit cases.
- **Actual:** `Σ max(0, D1_baseline − actual)` for sister products during the promo weeks.
- **Planned:** `net_incremental_cases × hist_cannib_rate(promoted pack, sister group)`, with rates from past actuals.
- **Cap:** cannibalized cases ≤ the promoted product's incremental cases.
- Sister products also on promo that week aren't measured; the event is flagged `cannib_overlap = true`.

**3. Trade spend scope**

| Component | Included | Reason |
|---|---|---|
| Discount × all promo-week cases | Yes | Core cost, paid on baseline volume too |
| Fixed fees (display, feature ad) | Yes | Tied directly to the event |
| Slotting, long-term deals, retailer margin | No | Not tied to one event (production note) |

**4. Break-even lift**

`breakeven_lift = (trade_spend ÷ baseline) ÷ (base_margin_per_case × (1 − hist_cannib_rate))`

Shown next to the prediction: "Predicted +18% vs. +22% needed → likely unprofitable."

**5. Databricks**
- **One UC SQL function:** `promo_copilot.gold.promo_roi(...)` returns `roi`, `incremental_profit`, `trade_spend`.
- Used by the gold `promo_event_roi` table (actuals), the serving endpoint (planned), the app and Genie. **The app and Genie can't disagree on ROI.**
- Margin and cost columns are tagged sensitive; bottler row-level security applies.
- D2's ROI sign accuracy uses the same function.

## Trade-offs accepted
- **Synthetic costs:** absolute $ values are illustrative; the method and the ranking of promos are what the demo proves.
- **Planned cannibalization is a historical average:** new mechanics or sister products may behave differently.
- **No halo credit:** conservative, consistent with D1.
- **Gross profit, not full P&L:** ROI is somewhat optimistic compared with Finance's view.
- **Sister group only:** switching between brands (Classic Cola → Citrus Pop) and cross-category effects (sparkling → water) aren't counted. Water acts as a control group: its measured cannibalization should stay near zero.

## Why this matters to the business
- **Profit, not volume:** stops spend on promos that grow cases but lose money.
- **Portfolio view:** a promo that just moves shoppers from 12-packs to 2L is shown for what it is.
- **Discount on baseline volume made visible:** the most common reason promos don't pay back.
- **Break-even lift** gives deal-book builders a target before committing spend.

## Evidence to commit
- [ ] A worked example (trade spend split into baseline vs. incremental discount, GP, cannibalization, ROI, break-even).
- [ ] ROI under A vs. B vs. C for the same promos, with the **number that go from profitable to unprofitable** at each step.
- [ ] Measured cannibalization rates vs. the **true rate in the generator**.
- [ ] The UC function definition; one query showing the app and Genie return the same ROI.

## Production note: full P&L and halo effects
- **Full P&L:** add logistics, retailer margin, slotting and deal accruals from Finance/ERP data (e.g. SAP). Only the UC function changes.
- **Halo effects:** credit lift on complementary products, measured with the same baseline approach.
- **Wider cannibalization:** a two-level sister group (strong within brand, weak across sparkling brands), then across categories.
- **Uncertainty:** with the v2 Bayesian model, report "probability ROI > 0".

## Open items
- ~~Sister groups~~ → **Resolved:** same brand, all versions and packs; water excluded (see `SYNTHETIC_DATA.md`).
- Show break-even as a ratio (+22%) and in cases (+1,340); probably both.

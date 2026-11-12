# SYNTHETIC_DATA.md — Synthetic data generator

Promo Lift & ROI Copilot · notebook: `notebooks/01_generate_data.py` · config: `config.yaml` · Owner: Laura Barros

## Purpose
Generate realistic, **fully synthetic** bottler sales and promotion data with **known true effects built in**. Because the true values are known, every decision can be checked against them: D1 baseline vs. true baseline, D2 predicted lift vs. true lift, D3 measured cannibalization vs. true rate. No real CONA or bottler data is used.

## Scope

| Dimension | Value | Notes |
|---|---|---|
| History | **157 weeks** from 2024-01-01 (includes ISO week 53) | ≥ 2.5 years for D1; last ~6 months = D2 test window |
| Bottlers | **2** (Bottler North, Bottler South) | Row-level security tests |
| Retailers | 4 per bottler (grocery, mass, club, convenience) | Different promo response per channel |
| Stores | **60** (30 per bottler), 3 clusters | 3 open in year 2 (D1 fallback) |
| Products | **26**: 24 sparkling + 2 water | 2 launch in year 3 (D2 thin-history routing) |
| Rows | **~245K store-product-weeks** | Fast to run, big enough to train |

## Product catalog
**Fictional but realistic names**, so nothing can be mistaken for real CONA or bottler data. 3 brands × 2 versions × 4 packs = 24 sparkling products, plus 2 water products.

| Brand | Versions | Sister group |
|---|---|---|
| **Classic Cola** | Regular, Zero | `SG_CLASSIC_COLA` |
| **Citrus Pop** | Regular, Zero | `SG_CITRUS_POP` |
| **Orange Fizz** | Regular, Zero | `SG_ORANGE_FIZZ` |
| **Pure Spring Water** (control) | 20oz, 24-pack | none (`SG_NONE`) |

| Pack | Shelf price | COGS / unit case | β | Post-promo dip | Cannibalization |
|---|---|---|---|---|---|
| 12-pack cans (main promo pack) | $7.99 | $3.10 | −2.8 | 30–35% | **25%** |
| 2L bottle | $2.79 | $2.30 | −2.5 | 20–25% | **20%** |
| 6-pack minis (highest margin) | $5.49 | $6.25 | −2.2 | 15–20% | **15%** |
| 20oz single-serve | $2.29 | $4.90 | −1.8 | 3–7% | **10%** |

Dip and cannibalization are % of the promo's extra volume.
- Zero versions use the same shelf price, with COGS × 0.97.
- Water: 20oz $1.79 (COGS $3.25), 24-pack $4.99 (COGS $1.20); β −1.2; no dip, not cannibalized, doesn't cannibalize.
- Prices and COGS rise 4% each January, so margins stay stable over time.
- **Tuned after a full test run:** the first draft (β −2.5 to −4.0, double the COGS, 10–40% discounts) gave only 7.9% profitable promos, which isn't credible.

**Sister group = same brand, all versions and packs** (Classic Cola 12-pack takes volume from Classic Cola 2L, 20oz, minis and Zero), in proportion to each sister's baseline, at the promoted pack's rate. No cross-brand cannibalization (v2). **Water is outside every group**, so its measured cannibalization should stay near zero.

**Volume is in unit cases** (192 oz), the Coca-Cola system standard; each product has a `unit_case_factor` (12-pack 0.75, 2L 0.352, minis 0.234, 20oz 0.104), so packs can be added together and D3 margins stay consistent.

**Late launches (year 3):** Citrus Pop Zero 6-pack minis and Orange Fizz Zero 12-pack.

**Planted losing promos:** **Classic Cola 12-pack at 40% off with display and feature**, in every store, over **July 4th and Thanksgiving** each year. They look strong on gross lift and lose money after the dip, cannibalization and the discount on baseline volume.

## Tables generated (UC Volume → Lakeflow bronze)

| Table | Grain | Key columns |
|---|---|---|
| `dim_bottler` | bottler | `bottler_id`, name |
| `dim_store` | store | `store_id`, `bottler_id`, retailer, cluster, open_week |
| `dim_product` | product | `product_id`, `brand`, `version`, `category`, `pack`, `unit_case_factor`, `launch_week`, `sister_group` |
| `dim_calendar` | week | `week_id`, `week_start`, `fiscal_year`, `week_of_year`, `holiday` |
| `price_cost` | product × week | `regular_unit_price`, `price_per_unit_case`, `cogs_per_unit_case`, `margin_per_unit_case` |
| `promo_calendar` | promo event | `promo_id`, store, product, start/end week, `mechanic`, `qty_required`, `offer_price`, `display`, `feature`, `regular_unit_price`, `effective_discount`, `fixed_fees` |
| `sales_weekly` | store × product × week | `units`, `unit_cases`, `actual_price` |
| `truth_*` (**separate Volume, never used for training**) | various | baseline, lift (with `planted_case`), applied dip, cannibalization by promo → sister, anomalies, parameters, `truth_promo_roi`, `config_used.json` |

CSV files, one folder per table. An assertion stops any truth column (`true_*`, β, dip %, cannibalization rate, store size, channel response, planted label) from leaking into a raw table.

## Built-in effects (with known true values)

| Effect | How it's generated | Validates |
|---|---|---|
| **Base volume** | Per store × product level by cluster and pack, lognormal | — |
| **Trend** | +3% / year growth, −8% for one brand in year 3 | D1 trend factor |
| **Seasonality** | Summer peak (+35–40%), category-specific | D1 vs. rolling average |
| **Holidays** | 7 US holidays; **moving holidays shift week** each year | D1 holiday alignment |
| **Price sensitivity** | Lift = `(1 − discount)^β`, β by pack | D2 regression coefficients |
| **Display / feature** | Display ×1.20, feature ×1.15, plus ×1.10 when both are combined with ≥30% off | D2: why LightGBM should beat log-log |
| **Multi-buy** | Same effective discount as a TPR, plus a small extra effect (+5%) | D2 split-error check |
| **Promo fatigue** | Lift falls ~4% per promo in the last 13 weeks | D2 fatigue feature |
| **Forward buying** | Dip by pack, split 60/40 over **2 weeks** | D1 net lift |
| **Cannibalization** | 10–25% of lift by pack, from same-brand sisters | D3 measured vs. true rate |
| **Channel response** | Club and mass respond more to price, convenience less | D2 retailer feature |
| **Lift cap** | Lift ratio capped at 6× for realism | — |
| **Reduction cap** | Dip + cannibalization ≤ 90% of a week's baseline; applied values stored in truth | Keeps truth exact |
| **Noise / anomalies** | Lognormal noise (~8%); 1% stock-out weeks; one store remodel (4 weeks at −50%); none in planted promo weeks | D1 guardrails |

**Planted edge cases** (besides the losing holiday promos): 6 promos repeated in the same week last year (D1 guardrail), 6 sister products on promo in the same weeks (D3 `cannib_overlap`), 4 promos starting inside a post window (D1 overlap flag).

## Promo frequency
About 20–25% of store × product weeks on promo, typical for CSDs. Mix: 50% TPR, 30% multi-buy (2 for 80% / 3 for 72% of regular), 10% BOGO, 10% display-only. **TPR discounts 10–30%**; only the planted holiday promos use 40%. Promos last 1–2 weeks; 30% get a display, 20% a feature ad. Fixed fees: $15 display, $25 feature per store per event. Normal promos are always at least 3 weeks apart, so any overlap with a post window is a planted case.

## Implementation
- pandas/NumPy, **fixed seed (42)**, all parameters in `config.yaml`; each effect can be switched off under `effects_enabled`.
- Writes to `/Volumes/promo_copilot/raw/landing/` for Lakeflow `read_files`; truth to `/Volumes/promo_copilot/raw/truth/`, read only by evaluation notebooks.
- Runtime: about 20 seconds.

## Validation
The notebook's last cell runs 10 checks against the config targets (promo share, mix, water never cannibalized, planted cases present, planted holiday promos all lose money, 30–60% of normal promos profitable, caps). Results and run details are recorded in `evidence/PHASE_01.md` (E-0101 sandbox, E-0102 workspace) and `validation/TEST_LOG.md`.

**Story in the data:** 20oz and 6-pack mini promos are often profitable; **12-pack and 2L promos rarely are**, because most of the discount is paid on high baseline volume that would have sold anyway.

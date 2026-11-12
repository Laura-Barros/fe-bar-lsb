# SYNTHETIC_DATA.md

Fully synthetic, seeded data (seed 42) with **known true effects**, so every decision is scored against ground truth. Parameters: `config.yaml`. Code: `src/generation/`, run by `notebooks/01_generate_data.py`.

**Scope:** 157 weeks from 2024-01-01 (includes ISO week 53) · 2 bottlers · 60 stores (grocery, mass, club, convenience; 3 clusters; 3 open in year 2) · 26 products: 3 fictional brands (Classic Cola, Citrus Pop, Orange Fizz) × Regular/Zero × 4 packs (12-pack, 2L, 6-pack minis, 20oz) + 2 water controls · ~245K store-product-weeks · volume in unit cases.

**Built-in effects:** trend and one brand shock; summer seasonality; 7 holidays on their real dates; price sensitivity `(1 − discount)^β` by pack; display, feature and their interaction with deep discounts; multi-buy extra; promo fatigue; 2-week forward-buying dip; same-brand cannibalization (none for water); channel response; 6× lift cap; noise, stock-outs and one store remodel.

**Promos:** ~22% of weeks; 50% price cuts (10–30% off), 30% multi-buy, 10% BOGO, 10% display-only; normal promos at least 3 weeks apart, so any post-window overlap is planted.

**Planted cases:** Classic Cola 12-pack at 40% off with display and feature, every store, every July 4th and Thanksgiving (all lose money); 6 promoted-last-year, 6 sister-overlap and 4 post-window-overlap promos.

**Outputs:** landing Volume — `dim_bottler`, `dim_store`, `dim_product`, `dim_calendar`, `price_cost`, `promo_calendar`, `sales_weekly`. Truth Volume — baseline, lift, dip, cannibalization, anomalies, parameters, `truth_promo_roi`, `config_used.json`; never used for training, and an assertion blocks truth columns from raw tables.

**Tuning:** the first config gave only 7.9% profitable promos; lower price sensitivity, halved COGS and a 10–30% price-cut range give 35% (T-0101 → T-0102).

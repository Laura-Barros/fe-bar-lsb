# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 01_generate_data — synthetic bottler sales and promotions
# MAGIC Logic lives in `src/generation/`; parameters in `config.yaml`; design in `SYNTHETIC_DATA.md`. Truth is written separately and never used for training.

# COMMAND ----------

# 0. Setup
import os, sys, json, yaml
import numpy as np, pandas as pd
ROOT = os.path.abspath('..') if os.path.exists('../config.yaml') else os.path.abspath('.')
sys.path.insert(0, ROOT)
from src.generation.state import S
from src.generation import calendar_dims as cd, promos as pm, effects as ef, outputs as out
with open(os.path.join(ROOT, 'config.yaml')) as f:
    CFG = yaml.safe_load(f)
S.CFG, S.FX, S.KEYS = CFG, CFG['effects_enabled'], ['store_id', 'product_id', 'week_id']
rng = np.random.default_rng(CFG['seed'])
print('seed', CFG['seed'], '| effects on:', [k for k, v in S.FX.items() if v])

# COMMAND ----------

# 1. Calendar, dimensions, price and cost
S.calendar = cd.build_calendar(CFG); S.N_WEEKS = len(S.calendar)
S.bottlers = cd.build_bottlers(CFG)
S.stores = cd.build_stores(CFG, S.calendar, rng)
S.products = cd.build_products(CFG, S.calendar)
S.price_cost = cd.build_price_cost(S.products, S.calendar, CFG)
assert len(S.products) == 26 and (S.price_cost['margin_per_unit_case'] > 0).all()
print('53-week year:', (S.calendar['week_of_year'] == 53).any(), '| stores', len(S.stores), '| products', len(S.products))
display(S.calendar[S.calendar['holiday'].notna()])

# COMMAND ----------

# 2. Promo calendar with planted cases
S.PRICE = S.price_cost.set_index(['product_id', 'week_id'])['regular_unit_price']
S.ACTIVE_FROM = {(s, p): max(o, l) for s, o in zip(S.stores['store_id'], S.stores['open_week'])
                 for p, l in zip(S.products['product_id'], S.products['launch_week'])}
S.promos = pm.finalize_promos(pm.plant_demo_cases(pm.build_promo_calendar(CFG, rng), CFG, rng), CFG)
S.promo_weeks = pm.expand_promo_weeks(S.promos)
S.active_weeks = sum(S.N_WEEKS - a for a in S.ACTIVE_FROM.values())
print(f'promo events={len(S.promos):,}  promo weeks={len(S.promo_weeks):,}  share on promo={len(S.promo_weeks) / S.active_weeks:.1%}')
display(S.promos['planted_case'].value_counts())

# COMMAND ----------

# 3. True effects and observed sales
S.baseline = ef.true_baseline(CFG, rng)
S.lift = ef.true_lift(CFG)
dip_raw, S.dip_params = ef.post_promo_dip(CFG, rng)
S.reductions, S.cannib_pairs = ef.apply_reduction_cap(dip_raw, ef.cannibalization(CFG), CFG)
S.sales_full = ef.observed_sales(CFG, rng)
S.sales_weekly = S.sales_full[S.KEYS + ['units', 'unit_cases', 'actual_price']]
print(f"sales_weekly rows={len(S.sales_weekly):,}  total unit cases={S.sales_weekly['unit_cases'].sum():,.0f}")
display(S.sales_full['anomaly'].value_counts(dropna=False))

# COMMAND ----------

# 4. Write raw (landing) and truth Volumes
raw, truth = out.split_raw_truth()
written = pd.concat([out.write_tables(raw, CFG['paths']['landing']).assign(zone='landing'),
                     out.write_tables(truth, CFG['paths']['truth']).assign(zone='truth')])
with open(os.path.join(CFG['paths']['truth'], 'config_used.json'), 'w') as f:
    json.dump(CFG, f, indent=2, default=str)
display(written)

# COMMAND ----------

# 5. Validation: 10 checks (record results in evidence/PHASE_01.md)
roi = out.true_event_roi(CFG)
os.makedirs(os.path.join(CFG['paths']['truth'], 'truth_promo_roi'), exist_ok=True)
roi.to_csv(os.path.join(CFG['paths']['truth'], 'truth_promo_roi', 'truth_promo_roi.csv'), index=False)
summary = out.validate(roi)
display(summary)
roi['discount_band'] = pd.cut(roi['effective_discount'], [-0.01, 0.0, 0.15, 0.25, 0.35, 0.6],
                              labels=['display only', '<=15%', '15-25%', '25-35%', '>35%'])
display(roi[roi['planted_case'].isna()].merge(S.products[['product_id', 'pack']])
        .pivot_table(index='pack', columns='discount_band', values='roi', aggfunc=lambda x: (x > 0).mean(), observed=False).round(2))
assert summary['pass'].all(), 'Some checks failed: tune config.yaml and re-run'
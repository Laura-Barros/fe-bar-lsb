"""Write raw/truth CSVs (one folder per table), true event ROI (same formula as D3 promo_roi()), 10 validation checks."""
import os
import numpy as np
import pandas as pd
from .state import S
def write_tables(tables, root):
  out = []
  for name, df in tables.items():
    folder = os.path.join(root, name)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f'{name}.csv')
    df.to_csv(path, index=False)
    out.append({'table': name, 'rows': len(df), 'cols': df.shape[1], 'path': path, 'size_mb': round(os.path.getsize(path) / 1000000.0, 2)})
  return pd.DataFrame(out)

def true_event_roi(cfg):
  pc = S.price_cost.set_index(['product_id', 'week_id'])
  l = S.lift.join(pc[['price_per_unit_case', 'margin_per_unit_case']], on=['product_id', 'week_id'])
  l['promo_cases'] = l['true_baseline'] + l['true_incremental']
  l['discount_cost'] = l['promo_cases'] * l['price_per_unit_case'] * l['promo_id'].map(S.promos.set_index('promo_id')['effective_discount'])
  ev = l.groupby('promo_id').agg(incremental=('true_incremental', 'sum'), promo_cases=('promo_cases', 'sum'), discount_cost=('discount_cost', 'sum'), margin=('margin_per_unit_case', 'mean'))
  ev = ev.join(S.promos.set_index('promo_id')[['store_id', 'product_id', 'end_week', 'mechanic', 'effective_discount', 'fixed_fees', 'planted_case']])
  w = cfg['promotions']['post_window_weeks']
  post = ev[['store_id', 'product_id', 'end_week']].reset_index()
  post = post.loc[post.index.repeat(w)].copy()
  post['week_id'] = post['end_week'] + 1 + post.groupby(level=0).cumcount()
  ev['dip'] = post.merge(S.reductions[S.KEYS + ['true_dip']], on=S.KEYS, how='left').groupby('promo_id')['true_dip'].sum()
  can = S.cannib_pairs.join(pc['margin_per_unit_case'], on=['sister_id', 'week_id'])
  can['lost_gp'] = can['true_cannibalized'] * can['margin_per_unit_case']
  ev['cannibalized'] = can.groupby('promo_id')['true_cannibalized'].sum()
  ev['cannib_gp'] = can.groupby('promo_id')['lost_gp'].sum()
  ev = ev.fillna({'dip': 0.0, 'cannibalized': 0.0, 'cannib_gp': 0.0})
  ev['net_incremental'] = ev['incremental'] - ev['dip']
  ev['trade_spend'] = ev['discount_cost'] + ev['fixed_fees']
  ev['incremental_gp'] = ev['net_incremental'] * ev['margin'] - ev['cannib_gp']
  ev['incremental_profit'] = ev['incremental_gp'] - ev['trade_spend']
  ev['roi'] = ev['incremental_profit'] / ev['trade_spend'].where(ev['trade_spend'] > 0)
  return ev.reset_index()

def split_raw_truth():
  raw = {'dim_bottler': S.bottlers, 'dim_store': S.stores[['store_id', 'bottler_id', 'retailer', 'cluster', 'open_week']], 'dim_product': S.products[['product_id', 'brand', 'version', 'category', 'pack', 'unit_case_factor', 'launch_week', 'sister_group']], 'dim_calendar': S.calendar[['week_id', 'week_start', 'fiscal_year', 'week_of_year', 'holiday']], 'price_cost': S.price_cost, 'promo_calendar': S.promos.drop(columns=['planted_case', 'discount']), 'sales_weekly': S.sales_weekly}
  truth = {'truth_baseline': S.baseline, 'truth_lift': S.lift.merge(S.promos[['promo_id', 'planted_case']], on='promo_id'), 'truth_dip': S.reductions, 'truth_cannibalized': S.cannib_pairs, 'truth_anomalies': S.sales_full.loc[S.sales_full['anomaly'].notna(), S.KEYS + ['anomaly']], 'truth_dip_params': S.dip_params, 'truth_product_params': S.products[['product_id', 'beta', 'cannib_rate', 'dip_pct_low', 'dip_pct_high', 'cogs_per_unit_case']], 'truth_store_params': S.stores[['store_id', 'store_size', 'price_response']]}
  leak = ('true_', 'planted', 'beta', 'cannib_rate', 'dip_pct', 'price_response', 'store_size')
  for name, df in raw.items():
    leaked = [c for c in df.columns if c.startswith(leak)]
    assert not leaked, f'truth column leaked into raw table {name}: {leaked}'
  return raw, truth

def validate(roi):
  pr = S.CFG['promotions']; pc = S.CFG['planted_cases']
  nr = roi[roi['planted_case'].isna() & roi['roi'].notna()]
  pl = roi[roi['planted_case'] == 'losing_holiday']
  wi = set(S.products.query("category == 'water'")['product_id'])
  mx = S.promos.loc[S.promos['planted_case'].isna(), 'mechanic'].value_counts(normalize=True)
  sh = len(S.promo_weeks) / S.active_weeks
  ct = S.promos['planted_case'].value_counts()
  c = [('53-week year', 'True', str((S.calendar['week_of_year']==53).any()), (S.calendar['week_of_year']==53).any()),
  ('products', '26', str(len(S.products)), len(S.products)==26),
  ('promo share', '20-25%', f'{sh:.1%}', pr['share_of_weeks'][0]<=sh<=pr['share_of_weeks'][1]),
  ('mix', str(pr['mechanic_mix']), str(mx.round(2).to_dict()), all(abs(mx.get(k,0)-v)<=0.05 for k,v in pr['mechanic_mix'].items())),
  ('water cannib', '0', str(int(S.cannib_pairs['sister_id'].isin(wi).sum())), not S.cannib_pairs['sister_id'].isin(wi).any()),
  ('planted', str({k:pc[k] for k in ['promoted_ly_week','sister_overlap','overlap_in_post_window']}), str(ct.to_dict()),
      ct.get('promoted_ly',0)==pc['promoted_ly_week'] and ct.get('sister_overlap',0)==pc['sister_overlap'] and ct.get('post_window_overlap',0)==pc['overlap_in_post_window']),
  ('planted lose', '100%', f"{(pl['roi']<0).mean():.0%}", len(pl)>0 and bool((pl['roi']<0).all())),
  ('normal prof', '30-60%', f"{(nr['roi']>0).mean():.1%}", 0.3<=(nr['roi']>0).mean()<=0.6),
  ('lift cap', '<5%', f"{(S.lift['true_lift_ratio']>=pr['max_lift_ratio']).mean():.1%}", (S.lift['true_lift_ratio']>=pr['max_lift_ratio']).mean()<0.05),
  ('red cap', '<2%', f"{(S.reductions['reduction_scale']<1).mean():.2%}", (S.reductions['reduction_scale']<1).mean()<0.02)]
  return pd.DataFrame(c, columns=['check','expected','actual','pass'])

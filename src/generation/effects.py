"""True effects: baseline, lift, post-promo dip, cannibalization, reduction cap, observed sales."""
import numpy as np
import pandas as pd
from .state import S
def true_baseline(cfg, rng):
    b = cfg['baseline']
    sp = S.stores[['store_id', 'store_size', 'cluster']].merge(S.products[['product_id', 'brand', 'category', 'pack']], how='cross')
    sp['base_level'] = rng.lognormal(b['base_level_lognormal']['mean'], b['base_level_lognormal']['sigma'], len(sp)) * sp['store_size'] * sp['cluster'].map({1: 1.3, 2: 1.0, 3: 0.75})
    g = sp.merge(S.calendar[['week_id', 'week_of_year', 'data_year', 'holiday_uplift']], how='cross')
    trend = (1 + b['trend_per_year']) ** (g['week_id'] / 52) if S.FX['trend'] else 1.0
    shock = np.where((g['brand'] == b['brand_shock']['brand']) & (g['data_year'] >= b['brand_shock']['year']), 1 + b['brand_shock']['change'], 1.0) if S.FX['trend'] else 1.0
    peak = g['category'].map(b['seasonality_summer_peak'])
    season = 1 + (peak - 1) * 0.5 * (1 + np.cos(2 * np.pi * (g['week_of_year'] - 28) / 52)) if S.FX['seasonality'] else 1.0
    holiday = g['holiday_uplift'] if S.FX['holidays'] else 1.0
    noise = rng.lognormal(0, b['noise_sd'], len(g))
    g['true_baseline'] = g['base_level'] * trend * shock * season * holiday * noise
    active = pd.Series(S.ACTIVE_FROM).rename('active_from').rename_axis(['store_id', 'product_id']).reset_index()
    g = g.merge(active, on=['store_id', 'product_id'])
    g.loc[g['week_id'] < g['active_from'], 'true_baseline'] = 0.0
    return g[S.KEYS + ['true_baseline']]

def promo_fatigue_counts(promos):
    out = pd.Series(0, index=promos.index, name='fatigue_n')
    for _, grp in promos.groupby(['store_id', 'product_id']):
        s = grp['start_week'].to_numpy()
        order = np.argsort(s)
        ss = s[order]
        cnt = np.searchsorted(ss, ss, side='left') - np.searchsorted(ss, ss - 13, side='left')
        out.loc[grp.index[order]] = cnt
    return out

def true_lift(cfg):
    pr = cfg['promotions']
    fat = pd.concat([S.promos['promo_id'], promo_fatigue_counts(S.promos)], axis=1)
    pw = S.promo_weeks.merge(fat, on='promo_id').merge(S.products[['product_id', 'beta']], on='product_id').merge(S.stores[['store_id', 'price_response']], on='store_id').merge(S.baseline, on=S.KEYS)
    beta = pw['beta'] * (pw['price_response'] if S.FX['channel_response'] else 1.0)
    price_fx = (1 - pw['effective_discount']) ** beta
    disp_fx = 1.0
    if S.FX['display_feature']:
        disp_fx = np.where(pw['display'], pr['display_lift'], 1.0) * np.where(pw['feature'], pr['feature_lift'], 1.0) * np.where(pw['display'] & pw['feature'] & (pw['effective_discount'] >= pr['deep_discount_interaction']['threshold']), pr['deep_discount_interaction']['extra'], 1.0)
    mb_fx = np.where(pw['mechanic'] == 'multibuy', pr['multibuy_extra'], 1.0) if S.FX['multibuy_extra'] else 1.0
    fat_fx = np.maximum(0.5, 1 + pr['fatigue_per_promo_13w'] * pw['fatigue_n']) if S.FX['fatigue'] else 1.0
    pw['true_lift_ratio'] = np.minimum(price_fx * disp_fx * mb_fx * fat_fx, pr['max_lift_ratio'])
    pw['true_incremental'] = pw['true_baseline'] * (pw['true_lift_ratio'] - 1)
    return pw[['promo_id'] + S.KEYS + ['true_baseline', 'true_lift_ratio', 'true_incremental', 'fatigue_n']]

def post_promo_dip(cfg, rng):
    if not S.FX['post_promo_dip']:
        return (pd.DataFrame(columns=S.KEYS + ['true_dip']), pd.DataFrame(columns=['promo_id', 'dip_pct']))
    pr = cfg['promotions']
    ev = S.lift.groupby('promo_id')['true_incremental'].sum().clip(lower=0).rename('event_incremental').reset_index().merge(S.promos[['promo_id', 'store_id', 'product_id', 'end_week']]).merge(S.products[['product_id', 'dip_pct_low', 'dip_pct_high']])
    ev['dip_pct'] = rng.uniform(ev['dip_pct_low'], ev['dip_pct_high'])
    shares = np.asarray(pr['dip_week_shares'])
    rows = ev.loc[ev.index.repeat(pr['post_window_weeks'])].copy()
    k = rows.groupby(level=0).cumcount().to_numpy()
    rows['week_id'] = rows['end_week'] + 1 + k
    rows['true_dip'] = rows['event_incremental'] * rows['dip_pct'] * shares[k]
    rows = rows[rows['week_id'] < S.N_WEEKS]
    return (rows.groupby(S.KEYS, as_index=False)['true_dip'].sum(), ev[['promo_id', 'dip_pct']])

def cannibalization(cfg):
    cols = ['promo_id', 'store_id', 'product_id', 'sister_id', 'week_id', 'sis_base', 'true_cannibalized']
    if not S.FX['cannibalization']:
        return pd.DataFrame(columns=cols)
    meta = S.products.set_index('product_id')[['sister_group', 'cannib_rate']]
    pw = S.lift.join(meta, on='product_id')
    pw = pw[pw['sister_group'] != 'SG_NONE'].copy()
    pw['taken'] = pw['true_incremental'].clip(lower=0) * pw['cannib_rate']
    sis = S.products.loc[S.products['sister_group'] != 'SG_NONE', ['product_id', 'sister_group']].rename(columns={'product_id': 'sister_id'})
    pairs = pw[['promo_id', 'store_id', 'product_id', 'week_id', 'sister_group', 'taken']].merge(sis, on='sister_group')
    pairs = pairs[pairs['sister_id'] != pairs['product_id']]
    pairs = pairs.merge(S.baseline.rename(columns={'product_id': 'sister_id', 'true_baseline': 'sis_base'}), on=['store_id', 'sister_id', 'week_id'])
    denom = pairs.groupby(['promo_id', 'week_id'])['sis_base'].transform('sum')
    pairs['true_cannibalized'] = (pairs['taken'] * pairs['sis_base'] / denom.where(denom > 0)).fillna(0.0)
    return pairs[cols]

def apply_reduction_cap(dip, cannib_pairs, cfg):
    cap = cfg['promotions']['max_reduction_share']
    can_sis = cannib_pairs.groupby(['store_id', 'sister_id', 'week_id'], as_index=False)['true_cannibalized'].sum().rename(columns={'sister_id': 'product_id', 'true_cannibalized': 'cannib_received'})
    red = S.baseline.merge(dip, on=S.KEYS, how='left').merge(can_sis, on=S.KEYS, how='left').fillna({'true_dip': 0.0, 'cannib_received': 0.0})
    total = red['true_dip'] + red['cannib_received']
    scale = np.where(total > 0, np.minimum(1.0, cap * red['true_baseline'] / total.where(total > 0)), 1.0)
    red['true_dip'] *= scale
    red['cannib_received'] *= scale
    red['reduction_scale'] = scale
    sc = red.loc[red['cannib_received'] > 0, S.KEYS + ['reduction_scale']].rename(columns={'product_id': 'sister_id'})
    cannib_pairs = cannib_pairs.merge(sc, on=['store_id', 'sister_id', 'week_id'], how='left')
    cannib_pairs['true_cannibalized'] *= cannib_pairs['reduction_scale'].fillna(1.0)
    return (red[S.KEYS + ['true_dip', 'cannib_received', 'reduction_scale']], cannib_pairs.drop(columns='reduction_scale'))

def observed_sales(cfg, rng):
    s = S.baseline.merge(S.lift[S.KEYS + ['promo_id', 'true_incremental']], on=S.KEYS, how='left').merge(S.reductions, on=S.KEYS, how='left').fillna({'true_incremental': 0.0, 'true_dip': 0.0, 'cannib_received': 0.0})
    s['expected_uc'] = (s['true_baseline'] + s['true_incremental'] - s['true_dip'] - s['cannib_received']).clip(lower=0)
    s['anomaly'] = None
    if S.FX['anomalies']:
        an = cfg['anomalies']
        planted = s['promo_id'].isin(S.promos.loc[S.promos['planted_case'] == 'losing_holiday', 'promo_id'])
        stockout = (rng.random(len(s)) < an['stockout_share']) & (s['true_baseline'] > 0) & ~planted
        s.loc[stockout, 'anomaly'] = 'stockout'
        rem_store = rng.choice(S.stores.loc[S.stores['open_week'] == 0, 'store_id'], size=an['remodel']['stores'], replace=False)
        y2 = S.calendar.loc[S.calendar['data_year'] == 2, 'week_id']
        rem_start = int(rng.integers(y2.min(), y2.max() - an['remodel']['weeks']))
        remodel = s['store_id'].isin(rem_store) & s['week_id'].between(rem_start, rem_start + an['remodel']['weeks'] - 1)
        s.loc[remodel & s['anomaly'].isna() & ~planted, 'anomaly'] = 'remodel'
    factor = s['anomaly'].map({'stockout': 0.05, 'remodel': cfg['anomalies']['remodel']['volume_factor']}).fillna(1.0)
    s['unit_cases'] = (s['expected_uc'] * factor).round(3)
    s = s.merge(S.products[['product_id', 'unit_case_factor']], on='product_id').merge(S.price_cost[['product_id', 'week_id', 'regular_unit_price']], on=['product_id', 'week_id']).merge(S.promos[['promo_id', 'effective_discount']], on='promo_id', how='left')
    s['units'] = np.round(s['unit_cases'] / s['unit_case_factor']).astype(int)
    s['actual_price'] = (s['regular_unit_price'] * (1 - s['effective_discount'].fillna(0))).round(2)
    s.loc[s['true_baseline'] == 0, ['units', 'unit_cases']] = 0
    return s

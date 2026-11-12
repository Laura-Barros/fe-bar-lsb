"""Calendar with moving holidays, bottlers, stores, products, price/cost. See SYNTHETIC_DATA.md."""
from datetime import date, timedelta
from dateutil.easter import easter
import numpy as np
import pandas as pd
from .state import S
def _nth_weekday(year, month, weekday, n):
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(year, month + 1, 1) - timedelta(days=1) if month < 12 else date(year, 12, 31)
    return d - timedelta(days=(d.weekday() - weekday) % 7)

def holiday_dates(year):
    return {'super_bowl': _nth_weekday(year, 2, 6, 2), 'easter': easter(year), 'memorial_day': _nth_weekday(year, 5, 0, -1), 'july_4th': date(year, 7, 4), 'labor_day': _nth_weekday(year, 9, 0, 1), 'thanksgiving': _nth_weekday(year, 11, 3, 4), 'christmas': date(year, 12, 25)}

def build_calendar(cfg):
    start = pd.Timestamp(cfg['calendar']['start_week'])
    assert start.weekday() == 0, 'start_week must be a Monday'
    n = cfg['calendar']['n_weeks']
    weeks = pd.DataFrame({'week_start': start + pd.to_timedelta(7 * np.arange(n), unit='D')})
    weeks['week_id'] = np.arange(n)
    iso = weeks['week_start'].dt.isocalendar()
    weeks['fiscal_year'] = iso['year'].astype(int)
    weeks['week_of_year'] = iso['week'].astype(int)
    weeks['data_year'] = np.minimum(weeks['week_id'] // 52 + 1, 3)
    weeks['holiday'] = None
    for yr in weeks['week_start'].dt.year.unique():
        for name, d in holiday_dates(int(yr)).items():
            d = pd.Timestamp(d)
            m = (weeks['week_start'] <= d) & (d < weeks['week_start'] + pd.Timedelta(days=7))
            weeks.loc[m, 'holiday'] = name
    weeks['holiday_uplift'] = weeks['holiday'].map(cfg['calendar']['holidays']).fillna(1.0)
    return weeks[['week_id', 'week_start', 'fiscal_year', 'week_of_year', 'data_year', 'holiday', 'holiday_uplift']]

def build_bottlers(cfg):
    return pd.DataFrame(cfg['bottlers']).rename(columns={'id': 'bottler_id'})

def build_stores(cfg, calendar, rng):
    s = cfg['stores']
    rows = []
    for b in cfg['bottlers']:
        for i in range(s['per_bottler']):
            rows.append({'store_id': f'{b['id']}_S{i + 1:02d}', 'bottler_id': b['id'], 'retailer': s['retailers'][i % len(s['retailers'])], 'cluster': int(rng.integers(1, s['clusters'] + 1)), 'store_size': float(np.round(rng.lognormal(0, 0.35), 3)), 'open_week': 0})
    stores = pd.DataFrame(rows)
    y0 = calendar.loc[calendar['data_year'] == s['late_openings']['open_year'], 'week_id'].min()
    late = rng.choice(stores.index, size=s['late_openings']['count'], replace=False)
    stores.loc[late, 'open_week'] = y0 + rng.integers(0, 26, size=len(late))
    stores['price_response'] = stores['retailer'].map(s['channel_price_response'])
    return stores

def build_products(cfg, calendar):
    p = cfg['products']
    rows = []
    for brand in p['brands']:
        sg = 'SG_' + brand.upper().replace(' ', '_')
        for version in p['versions']:
            for pack, a in p['packs'].items():
                rows.append({'brand': brand, 'version': version, 'category': 'sparkling', 'pack': pack, 'unit_case_factor': a['unit_case_factor'], 'regular_price': a['price'], 'cogs_per_unit_case': a['cogs_uc'] * (p['zero_cogs_multiplier'] if version == 'Zero' else 1.0), 'beta': a['beta'], 'cannib_rate': a['cannib_rate'], 'dip_pct_low': a['dip_pct'][0], 'dip_pct_high': a['dip_pct'][1], 'sister_group': sg, 'launch_week': 0})
    for pack, a in p['water'].items():
        rows.append({'brand': 'Pure Spring Water', 'version': 'Regular', 'category': 'water', 'pack': pack, 'unit_case_factor': a['unit_case_factor'], 'regular_price': a['price'], 'cogs_per_unit_case': a['cogs_uc'], 'beta': a['beta'], 'cannib_rate': 0.0, 'dip_pct_low': 0.0, 'dip_pct_high': 0.0, 'sister_group': 'SG_NONE', 'launch_week': 0})
    products = pd.DataFrame(rows)
    products.insert(0, 'product_id', [f'P{i + 1:02d}' for i in range(len(products))])
    for ll in p['late_launches']:
        start = calendar.loc[calendar['data_year'] == ll['launch_year'], 'week_id'].min()
        m = (products['brand'] == ll['brand']) & (products['version'] == ll['version']) & (products['pack'] == ll['pack'])
        products.loc[m, 'launch_week'] = start + 4
    return products

def build_price_cost(products, calendar, cfg):
    inc = cfg['products']['annual_price_increase']
    yrs = (calendar['week_start'].dt.year - calendar['week_start'].dt.year.min()).to_numpy()
    weeks = calendar[['week_id']].assign(infl=(1 + inc) ** yrs)
    pc = products[['product_id', 'regular_price', 'cogs_per_unit_case', 'unit_case_factor']].merge(weeks, how='cross')
    pc['regular_unit_price'] = (pc['regular_price'] * pc['infl']).round(2)
    pc['cogs_per_unit_case'] = (pc['cogs_per_unit_case'] * pc['infl']).round(3)
    pc['price_per_unit_case'] = (pc['regular_unit_price'] / pc['unit_case_factor']).round(3)
    pc['margin_per_unit_case'] = (pc['price_per_unit_case'] - pc['cogs_per_unit_case']).round(3)
    return pc[['product_id', 'week_id', 'regular_unit_price', 'price_per_unit_case', 'cogs_per_unit_case', 'margin_per_unit_case']]

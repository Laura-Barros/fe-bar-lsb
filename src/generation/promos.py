"""Promo calendar: normal promos, planted demo cases, effective discount (D2 §0), fixed fees."""
import numpy as np
import pandas as pd
from .state import S
def _draw_event(store_id, product_id, start, cfg, rng):
    pr = cfg['promotions']
    dur = int(rng.integers(pr['duration_weeks'][0], pr['duration_weeks'][1] + 1))
    mech = str(rng.choice(list(pr['mechanic_mix']), p=list(pr['mechanic_mix'].values())))
    price = S.PRICE[product_id, min(start, S.N_WEEKS - 1)]
    disc, qty, offer = (0.0, 1, np.nan)
    if mech == 'tpr':
        disc = round(float(rng.uniform(*pr['discount_range'])), 2)
    elif mech == 'multibuy':
        o = pr['multibuy_offers'][int(rng.integers(len(pr['multibuy_offers'])))]
        qty, offer = (o['qty'], round(o['qty'] * price * o['price_factor'], 2))
    elif mech == 'bogo':
        qty, offer = (2, price)
    disp = mech == 'display_only' or rng.random() < pr['display_prob']
    feat = mech != 'display_only' and rng.random() < pr['feature_prob']
    return dict(store_id=store_id, product_id=product_id, start_week=start, end_week=start + dur - 1, mechanic=mech, discount=disc, qty_required=qty, offer_price=offer, display=bool(disp), feature=bool(feat), planted_case=None)

def build_promo_calendar(cfg, rng):
    pr = cfg['promotions']
    min_gap = pr['post_window_weeks'] + 1
    mean_dur = np.mean(pr['duration_weeks'])
    extra_mean = mean_dur / np.mean(pr['share_of_weeks']) - mean_dur - min_gap
    assert extra_mean > 0, 'share_of_weeks is too high for the minimum gap'
    p_gap = 1 / (1 + extra_mean)
    events = []
    for (s, p), first in S.ACTIVE_FROM.items():
        w = first + int(rng.integers(0, 6))
        while w < S.N_WEEKS:
            e = _draw_event(s, p, w, cfg, rng)
            if e['end_week'] >= S.N_WEEKS:
                break
            events.append(e)
            w = e['end_week'] + 1 + min_gap + int(rng.geometric(p_gap) - 1)
    return pd.DataFrame(events)

def _is_free(promos, store_id, product_id, start, end, buffer):
    o = promos[(promos['store_id'] == store_id) & (promos['product_id'] == product_id)]
    return not ((o['start_week'] <= end + buffer) & (o['end_week'] >= start - buffer)).any()

def _valid(ev):
    return 0 <= ev['start_week'] and ev['start_week'] >= S.ACTIVE_FROM[ev['store_id'], ev['product_id']] and (ev['end_week'] < S.N_WEEKS)

def plant_demo_cases(promos, cfg, rng):
    pc, buf = (cfg['planted_cases'], cfg['promotions']['post_window_weeks'] + 1)
    lh = pc['losing_holiday_promos']
    pid = S.products.loc[(S.products['brand'] == lh['brand']) & (S.products['version'] == lh['version']) & (S.products['pack'] == lh['pack']), 'product_id'].item()
    hol_weeks = S.calendar.loc[S.calendar['holiday'].isin(lh['holidays']), 'week_id'].tolist()
    new = []
    for s in S.stores['store_id']:
        for w in hol_weeks:
            if w < S.ACTIVE_FROM[s, pid]:
                continue
            clash = (promos['store_id'] == s) & (promos['product_id'] == pid) & (promos['start_week'] <= w + buf) & (promos['end_week'] >= w - buf)
            promos = promos[~clash]
            new.append(dict(store_id=s, product_id=pid, start_week=w, end_week=w, mechanic='tpr', discount=lh['discount'], qty_required=1, offer_price=np.nan, display=lh['display'], feature=lh['feature'], planted_case='losing_holiday'))
    promos = pd.concat([promos, pd.DataFrame(new)], ignore_index=True)
    sisters = S.products[S.products['sister_group'] != 'SG_NONE'].groupby('sister_group')['product_id'].apply(list).to_dict()
    sg_of = S.products.set_index('product_id')['sister_group'].to_dict()

    def promoted_ly(e):
        if e.start_week < 52:
            return None
        ev = {k: getattr(e, k) for k in ['store_id', 'product_id', 'mechanic', 'discount', 'qty_required', 'offer_price', 'display', 'feature']}
        return {**ev, 'start_week': e.start_week - 52, 'end_week': e.end_week - 52}

    def sister_overlap(e):
        if sg_of[e.product_id] == 'SG_NONE':
            return None
        sis = str(rng.choice([p for p in sisters[sg_of[e.product_id]] if p != e.product_id]))
        if e.start_week < S.ACTIVE_FROM[e.store_id, sis]:
            return None
        ev = _draw_event(e.store_id, sis, e.start_week, cfg, rng)
        return {**ev, 'end_week': e.end_week}

    def post_window(e):
        ev = _draw_event(e.store_id, e.product_id, e.end_week + int(rng.integers(1, 3)), cfg, rng)
        return {**ev, 'end_week': ev['start_week']}
    for n, make, tag, buffer in [(pc['promoted_ly_week'], promoted_ly, 'promoted_ly', buf), (pc['sister_overlap'], sister_overlap, 'sister_overlap', buf), (pc['overlap_in_post_window'], post_window, 'post_window_overlap', 0)]:
        base = promos[promos['planted_case'].isna()]
        added = 0
        for e in base.iloc[rng.permutation(len(base))].itertuples():
            if added == n:
                break
            ev = make(e)
            if ev is None or not _valid(ev):
                continue
            if tag == 'post_window_overlap':
                o = promos[(promos['store_id'] == ev['store_id']) & (promos['product_id'] == ev['product_id'])]
                if ((o['start_week'] <= ev['end_week']) & (o['end_week'] >= ev['start_week'])).any():
                    continue
            elif not _is_free(promos, ev['store_id'], ev['product_id'], ev['start_week'], ev['end_week'], buffer):
                continue
            promos = pd.concat([promos, pd.DataFrame([{**ev, 'planted_case': tag}])], ignore_index=True)
            added += 1
    return promos

def finalize_promos(promos, cfg):
    promos = promos.sort_values(['store_id', 'product_id', 'start_week']).reset_index(drop=True)
    promos.insert(0, 'promo_id', [f'PR{i:06d}' for i in range(len(promos))])
    idx = pd.MultiIndex.from_arrays([promos['product_id'], promos['start_week']])
    promos['regular_unit_price'] = S.PRICE.reindex(idx).to_numpy()
    promos['effective_discount'] = np.where(promos['offer_price'].notna(), 1 - promos['offer_price'] / (promos['qty_required'] * promos['regular_unit_price']), promos['discount']).round(4)
    fees = cfg['promotions']['fixed_fees']
    promos['fixed_fees'] = promos['display'].astype(int) * fees['display'] + promos['feature'].astype(int) * fees['feature']
    return promos

def expand_promo_weeks(promos):
    pw = promos.loc[promos.index.repeat(promos['end_week'] - promos['start_week'] + 1)].copy()
    pw['week_id'] = pw['start_week'] + pw.groupby(level=0).cumcount()
    return pw.reset_index(drop=True)

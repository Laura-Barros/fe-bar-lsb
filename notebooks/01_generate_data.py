# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %md
# MAGIC # 01_generate_data — synthetic bottler sales and promotions
# MAGIC Fully synthetic data with known true effects. Parameters: `config.yaml`. Truth tables are written separately and never used for training. See `SYNTHETIC_DATA.md`.

# COMMAND ----------

# 0. Setup
import os, json, yaml
import numpy as np
import pandas as pd
from datetime import date, timedelta
from dateutil.easter import easter

CFG_PATH = "../config.yaml" if os.path.exists("../config.yaml") else "config.yaml"
with open(CFG_PATH) as f:
    CFG = yaml.safe_load(f)

rng = np.random.default_rng(CFG["seed"])
LANDING = CFG["paths"]["landing"]
TRUTH = CFG["paths"]["truth"]
FX = CFG["effects_enabled"]
KEYS = ["store_id", "product_id", "week_id"]

print(f"seed={CFG['seed']}  weeks={CFG['calendar']['n_weeks']}  start={CFG['calendar']['start_week']}")
print("effects enabled:", [k for k, v in FX.items() if v])

# COMMAND ----------

# 1. Calendar and holidays
def _nth_weekday(year, month, weekday, n):
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = (date(year, month + 1, 1) - timedelta(days=1)) if month < 12 else date(year, 12, 31)
    return d - timedelta(days=(d.weekday() - weekday) % 7)

def holiday_dates(year):
    return {
        "super_bowl":   _nth_weekday(year, 2, 6, 2),
        "easter":       easter(year),
        "memorial_day": _nth_weekday(year, 5, 0, -1),
        "july_4th":     date(year, 7, 4),
        "labor_day":    _nth_weekday(year, 9, 0, 1),
        "thanksgiving": _nth_weekday(year, 11, 3, 4),
        "christmas":    date(year, 12, 25),
    }

def build_calendar(cfg):
    start = pd.Timestamp(cfg["calendar"]["start_week"])
    assert start.weekday() == 0, "start_week must be a Monday"
    n = cfg["calendar"]["n_weeks"]
    weeks = pd.DataFrame({"week_start": start + pd.to_timedelta(7 * np.arange(n), unit="D")})
    weeks["week_id"] = np.arange(n)
    iso = weeks["week_start"].dt.isocalendar()
    weeks["fiscal_year"] = iso["year"].astype(int)
    weeks["week_of_year"] = iso["week"].astype(int)
    weeks["data_year"] = np.minimum(weeks["week_id"] // 52 + 1, 3)
    weeks["holiday"] = None
    for yr in weeks["week_start"].dt.year.unique():
        for name, d in holiday_dates(int(yr)).items():
            d = pd.Timestamp(d)
            m = (weeks["week_start"] <= d) & (d < weeks["week_start"] + pd.Timedelta(days=7))
            weeks.loc[m, "holiday"] = name
    weeks["holiday_uplift"] = weeks["holiday"].map(cfg["calendar"]["holidays"]).fillna(1.0)
    return weeks[["week_id", "week_start", "fiscal_year", "week_of_year", "data_year", "holiday", "holiday_uplift"]]

calendar = build_calendar(CFG)
N_WEEKS = len(calendar)
print("53-week year present:", (calendar["week_of_year"] == 53).any())
display(calendar[calendar["holiday"].notna()])

# COMMAND ----------

# 2. Dimensions
def build_bottlers(cfg):
    return pd.DataFrame(cfg["bottlers"]).rename(columns={"id": "bottler_id"})

def build_stores(cfg, calendar, rng):
    s = cfg["stores"]
    rows = []
    for b in cfg["bottlers"]:
        for i in range(s["per_bottler"]):
            rows.append({"store_id": f"{b['id']}_S{i+1:02d}", "bottler_id": b["id"],
                         "retailer": s["retailers"][i % len(s["retailers"])],
                         "cluster": int(rng.integers(1, s["clusters"] + 1)),
                         "store_size": float(np.round(rng.lognormal(0, 0.35), 3)), "open_week": 0})
    stores = pd.DataFrame(rows)
    y0 = calendar.loc[calendar["data_year"] == s["late_openings"]["open_year"], "week_id"].min()
    late = rng.choice(stores.index, size=s["late_openings"]["count"], replace=False)
    stores.loc[late, "open_week"] = y0 + rng.integers(0, 26, size=len(late))
    stores["price_response"] = stores["retailer"].map(s["channel_price_response"])
    return stores

def build_products(cfg, calendar):
    p = cfg["products"]
    rows = []
    for brand in p["brands"]:
        sg = "SG_" + brand.upper().replace(" ", "_")
        for version in p["versions"]:
            for pack, a in p["packs"].items():
                rows.append({"brand": brand, "version": version, "category": "sparkling", "pack": pack,
                             "unit_case_factor": a["unit_case_factor"], "regular_price": a["price"],
                             "cogs_per_unit_case": a["cogs_uc"] * (p["zero_cogs_multiplier"] if version == "Zero" else 1.0),
                             "beta": a["beta"], "cannib_rate": a["cannib_rate"],
                             "dip_pct_low": a["dip_pct"][0], "dip_pct_high": a["dip_pct"][1],
                             "sister_group": sg, "launch_week": 0})
    for pack, a in p["water"].items():
        rows.append({"brand": "Pure Spring Water", "version": "Regular", "category": "water", "pack": pack,
                     "unit_case_factor": a["unit_case_factor"], "regular_price": a["price"],
                     "cogs_per_unit_case": a["cogs_uc"], "beta": a["beta"], "cannib_rate": 0.0,
                     "dip_pct_low": 0.0, "dip_pct_high": 0.0, "sister_group": "SG_NONE", "launch_week": 0})
    products = pd.DataFrame(rows)
    products.insert(0, "product_id", [f"P{i+1:02d}" for i in range(len(products))])
    for ll in p["late_launches"]:
        start = calendar.loc[calendar["data_year"] == ll["launch_year"], "week_id"].min()
        m = (products["brand"] == ll["brand"]) & (products["version"] == ll["version"]) & (products["pack"] == ll["pack"])
        products.loc[m, "launch_week"] = start + 4
    return products

bottlers = build_bottlers(CFG)
stores = build_stores(CFG, calendar, rng)
products = build_products(CFG, calendar)
print(f"bottlers={len(bottlers)}  stores={len(stores)}  products={len(products)}  "
      f"store-product-weeks={len(stores) * len(products) * N_WEEKS:,}")
display(stores.groupby(["bottler_id", "retailer"]).size().unstack())
display(products[["product_id", "brand", "version", "pack", "sister_group", "unit_case_factor", "launch_week"]])
assert (products.query("category == 'water'")["sister_group"] == "SG_NONE").all()
assert len(products) == 26

# COMMAND ----------

# 3. Price and cost (price and COGS rise together each January, so margins stay stable)
def build_price_cost(products, calendar, cfg):
    inc = cfg["products"]["annual_price_increase"]
    yrs = (calendar["week_start"].dt.year - calendar["week_start"].dt.year.min()).to_numpy()
    weeks = calendar[["week_id"]].assign(infl=(1 + inc) ** yrs)
    pc = products[["product_id", "regular_price", "cogs_per_unit_case", "unit_case_factor"]].merge(weeks, how="cross")
    pc["regular_unit_price"] = (pc["regular_price"] * pc["infl"]).round(2)
    pc["cogs_per_unit_case"] = (pc["cogs_per_unit_case"] * pc["infl"]).round(3)
    pc["price_per_unit_case"] = (pc["regular_unit_price"] / pc["unit_case_factor"]).round(3)
    pc["margin_per_unit_case"] = (pc["price_per_unit_case"] - pc["cogs_per_unit_case"]).round(3)
    return pc[["product_id", "week_id", "regular_unit_price", "price_per_unit_case",
               "cogs_per_unit_case", "margin_per_unit_case"]]

price_cost = build_price_cost(products, calendar, CFG)
assert (price_cost["margin_per_unit_case"] > 0).all(), "every pack needs a positive regular margin"
display(price_cost.merge(products[["product_id", "brand", "version", "pack"]])
        .merge(calendar[["week_id", "week_start"]])
        .assign(year=lambda d: d["week_start"].dt.year)
        .query("brand == 'Classic Cola' and version == 'Regular'")
        .groupby(["pack", "year"])[["regular_unit_price", "margin_per_unit_case"]].first()
        .unstack("year"))

# COMMAND ----------

# 4. Promo calendar (normal promos + planted cases)
PRICE = price_cost.set_index(["product_id", "week_id"])["regular_unit_price"]
ACTIVE_FROM = {(s, p): max(o, l)
               for s, o in zip(stores["store_id"], stores["open_week"])
               for p, l in zip(products["product_id"], products["launch_week"])}

def _draw_event(store_id, product_id, start, cfg, rng):
    pr = cfg["promotions"]
    dur = int(rng.integers(pr["duration_weeks"][0], pr["duration_weeks"][1] + 1))
    mech = str(rng.choice(list(pr["mechanic_mix"]), p=list(pr["mechanic_mix"].values())))
    price = PRICE[(product_id, min(start, N_WEEKS - 1))]
    disc, qty, offer = 0.0, 1, np.nan
    if mech == "tpr":
        disc = round(float(rng.uniform(*pr["discount_range"])), 2)
    elif mech == "multibuy":
        o = pr["multibuy_offers"][int(rng.integers(len(pr["multibuy_offers"])))]
        qty, offer = o["qty"], round(o["qty"] * price * o["price_factor"], 2)
    elif mech == "bogo":
        qty, offer = 2, price
    disp = mech == "display_only" or rng.random() < pr["display_prob"]
    feat = mech != "display_only" and rng.random() < pr["feature_prob"]
    return dict(store_id=store_id, product_id=product_id, start_week=start, end_week=start + dur - 1,
                mechanic=mech, discount=disc, qty_required=qty, offer_price=offer,
                display=bool(disp), feature=bool(feat), planted_case=None)

def build_promo_calendar(cfg, rng):
    # Random gap sized to hit the target promo share; normal promos never overlap a post window.
    pr = cfg["promotions"]
    min_gap = pr["post_window_weeks"] + 1
    mean_dur = np.mean(pr["duration_weeks"])
    extra_mean = mean_dur / np.mean(pr["share_of_weeks"]) - mean_dur - min_gap
    assert extra_mean > 0, "share_of_weeks is too high for the minimum gap"
    p_gap = 1 / (1 + extra_mean)
    events = []
    for (s, p), first in ACTIVE_FROM.items():
        w = first + int(rng.integers(0, 6))
        while w < N_WEEKS:
            e = _draw_event(s, p, w, cfg, rng)
            if e["end_week"] >= N_WEEKS:
                break
            events.append(e)
            w = e["end_week"] + 1 + min_gap + int(rng.geometric(p_gap) - 1)
    return pd.DataFrame(events)

def _is_free(promos, store_id, product_id, start, end, buffer):
    o = promos[(promos["store_id"] == store_id) & (promos["product_id"] == product_id)]
    return not ((o["start_week"] <= end + buffer) & (o["end_week"] >= start - buffer)).any()

def _valid(ev):
    return (0 <= ev["start_week"] and ev["start_week"] >= ACTIVE_FROM[(ev["store_id"], ev["product_id"])]
            and ev["end_week"] < N_WEEKS)

def plant_demo_cases(promos, cfg, rng):
    pc, buf = cfg["planted_cases"], cfg["promotions"]["post_window_weeks"] + 1
    lh = pc["losing_holiday_promos"]
    pid = products.loc[(products["brand"] == lh["brand"]) & (products["version"] == lh["version"])
                       & (products["pack"] == lh["pack"]), "product_id"].item()
    hol_weeks = calendar.loc[calendar["holiday"].isin(lh["holidays"]), "week_id"].tolist()
    new = []
    for s in stores["store_id"]:
        for w in hol_weeks:
            if w < ACTIVE_FROM[(s, pid)]:
                continue
            clash = ((promos["store_id"] == s) & (promos["product_id"] == pid)
                     & (promos["start_week"] <= w + buf) & (promos["end_week"] >= w - buf))
            promos = promos[~clash]
            new.append(dict(store_id=s, product_id=pid, start_week=w, end_week=w, mechanic="tpr",
                            discount=lh["discount"], qty_required=1, offer_price=np.nan,
                            display=lh["display"], feature=lh["feature"], planted_case="losing_holiday"))
    promos = pd.concat([promos, pd.DataFrame(new)], ignore_index=True)

    sisters = (products[products["sister_group"] != "SG_NONE"]
               .groupby("sister_group")["product_id"].apply(list).to_dict())
    sg_of = products.set_index("product_id")["sister_group"].to_dict()

    def promoted_ly(e):
        if e.start_week < 52:
            return None
        ev = {k: getattr(e, k) for k in ["store_id", "product_id", "mechanic", "discount", "qty_required",
                                         "offer_price", "display", "feature"]}
        return {**ev, "start_week": e.start_week - 52, "end_week": e.end_week - 52}

    def sister_overlap(e):
        if sg_of[e.product_id] == "SG_NONE":
            return None
        sis = str(rng.choice([p for p in sisters[sg_of[e.product_id]] if p != e.product_id]))
        if e.start_week < ACTIVE_FROM[(e.store_id, sis)]:
            return None
        ev = _draw_event(e.store_id, sis, e.start_week, cfg, rng)
        return {**ev, "end_week": e.end_week}

    def post_window(e):
        ev = _draw_event(e.store_id, e.product_id, e.end_week + int(rng.integers(1, 3)), cfg, rng)
        return {**ev, "end_week": ev["start_week"]}

    for n, make, tag, buffer in [(pc["promoted_ly_week"], promoted_ly, "promoted_ly", buf),
                                 (pc["sister_overlap"], sister_overlap, "sister_overlap", buf),
                                 (pc["overlap_in_post_window"], post_window, "post_window_overlap", 0)]:
        base = promos[promos["planted_case"].isna()]
        added = 0
        for e in base.iloc[rng.permutation(len(base))].itertuples():
            if added == n:
                break
            ev = make(e)
            if ev is None or not _valid(ev):
                continue
            if tag == "post_window_overlap":
                o = promos[(promos["store_id"] == ev["store_id"]) & (promos["product_id"] == ev["product_id"])]
                if ((o["start_week"] <= ev["end_week"]) & (o["end_week"] >= ev["start_week"])).any():
                    continue
            elif not _is_free(promos, ev["store_id"], ev["product_id"], ev["start_week"], ev["end_week"], buffer):
                continue
            promos = pd.concat([promos, pd.DataFrame([{**ev, "planted_case": tag}])], ignore_index=True)
            added += 1
    return promos

def finalize_promos(promos, cfg):
    promos = promos.sort_values(["store_id", "product_id", "start_week"]).reset_index(drop=True)
    promos.insert(0, "promo_id", [f"PR{i:06d}" for i in range(len(promos))])
    idx = pd.MultiIndex.from_arrays([promos["product_id"], promos["start_week"]])
    promos["regular_unit_price"] = PRICE.reindex(idx).to_numpy()
    promos["effective_discount"] = np.where(
        promos["offer_price"].notna(),
        1 - promos["offer_price"] / (promos["qty_required"] * promos["regular_unit_price"]),
        promos["discount"]).round(4)
    fees = cfg["promotions"]["fixed_fees"]
    promos["fixed_fees"] = promos["display"].astype(int) * fees["display"] + promos["feature"].astype(int) * fees["feature"]
    return promos

def expand_promo_weeks(promos):
    pw = promos.loc[promos.index.repeat(promos["end_week"] - promos["start_week"] + 1)].copy()
    pw["week_id"] = pw["start_week"] + pw.groupby(level=0).cumcount()
    return pw.reset_index(drop=True)

promos = build_promo_calendar(CFG, rng)
promos = plant_demo_cases(promos, CFG, rng)
promos = finalize_promos(promos, CFG)
promo_weeks = expand_promo_weeks(promos)

active_weeks = sum(N_WEEKS - f for f in ACTIVE_FROM.values())
print(f"promo events={len(promos):,}  promo weeks={len(promo_weeks):,}  "
      f"share of active weeks on promo={len(promo_weeks) / active_weeks:.1%}")
display(promos["mechanic"].value_counts(normalize=True).round(3))
display(promos.groupby("mechanic")["effective_discount"].describe().round(3))
display(promos["planted_case"].value_counts())
normal = promos[promos["planted_case"].isna()]
gap = normal.groupby(["store_id", "product_id"])["start_week"].shift(-1) - normal["end_week"]
assert (gap.dropna() > CFG["promotions"]["post_window_weeks"]).all(), "normal promos overlap a post window"
assert promos["effective_discount"].between(0, 0.6).all()

# COMMAND ----------

# 5. True baseline (unit cases, no promo effects)
def true_baseline(cfg, rng):
    b = cfg["baseline"]
    sp = stores[["store_id", "store_size", "cluster"]].merge(
        products[["product_id", "brand", "category", "pack"]], how="cross")
    sp["base_level"] = (rng.lognormal(b["base_level_lognormal"]["mean"], b["base_level_lognormal"]["sigma"], len(sp))
                        * sp["store_size"] * sp["cluster"].map({1: 1.3, 2: 1.0, 3: 0.75}))
    g = sp.merge(calendar[["week_id", "week_of_year", "data_year", "holiday_uplift"]], how="cross")
    trend = (1 + b["trend_per_year"]) ** (g["week_id"] / 52) if FX["trend"] else 1.0
    shock = (np.where((g["brand"] == b["brand_shock"]["brand"]) & (g["data_year"] >= b["brand_shock"]["year"]),
                      1 + b["brand_shock"]["change"], 1.0) if FX["trend"] else 1.0)
    peak = g["category"].map(b["seasonality_summer_peak"])
    season = (1 + (peak - 1) * 0.5 * (1 + np.cos(2 * np.pi * (g["week_of_year"] - 28) / 52))
              if FX["seasonality"] else 1.0)
    holiday = g["holiday_uplift"] if FX["holidays"] else 1.0
    noise = rng.lognormal(0, b["noise_sd"], len(g))
    g["true_baseline"] = g["base_level"] * trend * shock * season * holiday * noise
    active = (pd.Series(ACTIVE_FROM).rename("active_from").rename_axis(["store_id", "product_id"]).reset_index())
    g = g.merge(active, on=["store_id", "product_id"])
    g.loc[g["week_id"] < g["active_from"], "true_baseline"] = 0.0
    return g[KEYS + ["true_baseline"]]

baseline = true_baseline(CFG, rng)
assert len(baseline) == len(stores) * len(products) * N_WEEKS
assert (baseline["true_baseline"] >= 0).all()
ex_store = stores.loc[stores["open_week"] == 0, "store_id"].iloc[0]
ex_pid = products.query("brand == 'Classic Cola' and version == 'Regular' and pack == '12pk_can'")["product_id"].item()
display(baseline.query("store_id == @ex_store and product_id == @ex_pid")
        .merge(calendar[["week_id", "week_start", "holiday"]]))

# COMMAND ----------

# 6. True lift (promo weeks only)
def promo_fatigue_counts(promos):
    out = pd.Series(0, index=promos.index, name="fatigue_n")
    for _, grp in promos.groupby(["store_id", "product_id"]):
        s = grp["start_week"].to_numpy()
        order = np.argsort(s)
        ss = s[order]
        cnt = np.searchsorted(ss, ss, side="left") - np.searchsorted(ss, ss - 13, side="left")
        out.loc[grp.index[order]] = cnt
    return out

def true_lift(cfg):
    pr = cfg["promotions"]
    fat = pd.concat([promos["promo_id"], promo_fatigue_counts(promos)], axis=1)
    pw = (promo_weeks.merge(fat, on="promo_id")
          .merge(products[["product_id", "beta"]], on="product_id")
          .merge(stores[["store_id", "price_response"]], on="store_id")
          .merge(baseline, on=KEYS))
    beta = pw["beta"] * (pw["price_response"] if FX["channel_response"] else 1.0)
    price_fx = (1 - pw["effective_discount"]) ** beta
    disp_fx = 1.0
    if FX["display_feature"]:
        disp_fx = (np.where(pw["display"], pr["display_lift"], 1.0) * np.where(pw["feature"], pr["feature_lift"], 1.0)
                   * np.where(pw["display"] & pw["feature"]
                              & (pw["effective_discount"] >= pr["deep_discount_interaction"]["threshold"]),
                              pr["deep_discount_interaction"]["extra"], 1.0))
    mb_fx = np.where(pw["mechanic"] == "multibuy", pr["multibuy_extra"], 1.0) if FX["multibuy_extra"] else 1.0
    fat_fx = np.maximum(0.5, 1 + pr["fatigue_per_promo_13w"] * pw["fatigue_n"]) if FX["fatigue"] else 1.0
    pw["true_lift_ratio"] = np.minimum(price_fx * disp_fx * mb_fx * fat_fx, pr["max_lift_ratio"])
    pw["true_incremental"] = pw["true_baseline"] * (pw["true_lift_ratio"] - 1)
    return pw[["promo_id"] + KEYS + ["true_baseline", "true_lift_ratio", "true_incremental", "fatigue_n"]]

lift = true_lift(CFG)
assert not lift.duplicated(KEYS).any(), "one promo per store x product x week expected"
ev = lift.merge(promos[["promo_id", "mechanic", "planted_case"]]).merge(products[["product_id", "pack"]])
display(ev.pivot_table(index="pack", columns="mechanic", values="true_lift_ratio", aggfunc="median").round(2))
print(f"capped at max_lift_ratio: {(ev['true_lift_ratio'] >= CFG['promotions']['max_lift_ratio']).mean():.1%}")
display(ev.groupby(ev["planted_case"].fillna("normal"))["true_lift_ratio"].describe().round(2))

# COMMAND ----------

# 7. Post-promo dip and cannibalization (applied truth, unit cases)
def post_promo_dip(cfg, rng):
    if not FX["post_promo_dip"]:
        return pd.DataFrame(columns=KEYS + ["true_dip"]), pd.DataFrame(columns=["promo_id", "dip_pct"])
    pr = cfg["promotions"]
    ev = (lift.groupby("promo_id")["true_incremental"].sum().clip(lower=0).rename("event_incremental").reset_index()
          .merge(promos[["promo_id", "store_id", "product_id", "end_week"]])
          .merge(products[["product_id", "dip_pct_low", "dip_pct_high"]]))
    ev["dip_pct"] = rng.uniform(ev["dip_pct_low"], ev["dip_pct_high"])
    shares = np.asarray(pr["dip_week_shares"])
    rows = ev.loc[ev.index.repeat(pr["post_window_weeks"])].copy()
    k = rows.groupby(level=0).cumcount().to_numpy()
    rows["week_id"] = rows["end_week"] + 1 + k
    rows["true_dip"] = rows["event_incremental"] * rows["dip_pct"] * shares[k]
    rows = rows[rows["week_id"] < N_WEEKS]
    return rows.groupby(KEYS, as_index=False)["true_dip"].sum(), ev[["promo_id", "dip_pct"]]

def cannibalization(cfg):
    cols = ["promo_id", "store_id", "product_id", "sister_id", "week_id", "sis_base", "true_cannibalized"]
    if not FX["cannibalization"]:
        return pd.DataFrame(columns=cols)
    meta = products.set_index("product_id")[["sister_group", "cannib_rate"]]
    pw = lift.join(meta, on="product_id")
    pw = pw[pw["sister_group"] != "SG_NONE"].copy()
    pw["taken"] = pw["true_incremental"].clip(lower=0) * pw["cannib_rate"]
    sis = (products.loc[products["sister_group"] != "SG_NONE", ["product_id", "sister_group"]]
           .rename(columns={"product_id": "sister_id"}))
    pairs = pw[["promo_id", "store_id", "product_id", "week_id", "sister_group", "taken"]].merge(sis, on="sister_group")
    pairs = pairs[pairs["sister_id"] != pairs["product_id"]]
    pairs = pairs.merge(baseline.rename(columns={"product_id": "sister_id", "true_baseline": "sis_base"}),
                        on=["store_id", "sister_id", "week_id"])
    denom = pairs.groupby(["promo_id", "week_id"])["sis_base"].transform("sum")
    pairs["true_cannibalized"] = (pairs["taken"] * pairs["sis_base"] / denom.where(denom > 0)).fillna(0.0)
    return pairs[cols]

def apply_reduction_cap(dip, cannib_pairs, cfg):
    # Dip + cannibalization can't exceed max_reduction_share x baseline; applied (scaled) values are kept as truth.
    cap = cfg["promotions"]["max_reduction_share"]
    can_sis = (cannib_pairs.groupby(["store_id", "sister_id", "week_id"], as_index=False)["true_cannibalized"].sum()
               .rename(columns={"sister_id": "product_id", "true_cannibalized": "cannib_received"}))
    red = (baseline.merge(dip, on=KEYS, how="left").merge(can_sis, on=KEYS, how="left")
           .fillna({"true_dip": 0.0, "cannib_received": 0.0}))
    total = red["true_dip"] + red["cannib_received"]
    scale = np.where(total > 0, np.minimum(1.0, cap * red["true_baseline"] / total.where(total > 0)), 1.0)
    red["true_dip"] *= scale
    red["cannib_received"] *= scale
    red["reduction_scale"] = scale
    sc = red.loc[red["cannib_received"] > 0, KEYS + ["reduction_scale"]].rename(columns={"product_id": "sister_id"})
    cannib_pairs = cannib_pairs.merge(sc, on=["store_id", "sister_id", "week_id"], how="left")
    cannib_pairs["true_cannibalized"] *= cannib_pairs["reduction_scale"].fillna(1.0)
    return red[KEYS + ["true_dip", "cannib_received", "reduction_scale"]], cannib_pairs.drop(columns="reduction_scale")

dip_raw, dip_params = post_promo_dip(CFG, rng)
cannib_raw = cannibalization(CFG)
reductions, cannib_pairs = apply_reduction_cap(dip_raw, cannib_raw, CFG)

pk = products[["product_id", "pack", "category"]]
inc_by_pack = lift.merge(pk).groupby(["category", "pack"])["true_incremental"].sum()
dip_by_pack = dip_raw.merge(pk).groupby(["category", "pack"])["true_dip"].sum()
can_by_pack = cannib_pairs.merge(pk).groupby(["category", "pack"])["true_cannibalized"].sum()
display(pd.DataFrame({"incremental_uc": inc_by_pack, "dip_pct": dip_by_pack / inc_by_pack,
                      "cannib_pct": can_by_pack / inc_by_pack}).fillna(0).round(3))
water = products.query("category == 'water'")["product_id"]
assert reductions.loc[reductions["product_id"].isin(water), ["true_dip", "cannib_received"]].sum().sum() == 0, \
       "water must have no dip and never be cannibalized"
print(f"weeks scaled by the reduction cap: {(reductions['reduction_scale'] < 1).mean():.2%}")

# COMMAND ----------

# 8. Observed sales (only what a bottler would see goes to sales_weekly)
def observed_sales(cfg, rng):
    s = (baseline.merge(lift[KEYS + ["promo_id", "true_incremental"]], on=KEYS, how="left")
                 .merge(reductions, on=KEYS, how="left")
                 .fillna({"true_incremental": 0.0, "true_dip": 0.0, "cannib_received": 0.0}))
    s["expected_uc"] = (s["true_baseline"] + s["true_incremental"] - s["true_dip"] - s["cannib_received"]).clip(lower=0)
    s["anomaly"] = None
    if FX["anomalies"]:
        an = cfg["anomalies"]
        planted = s["promo_id"].isin(promos.loc[promos["planted_case"] == "losing_holiday", "promo_id"])
        stockout = (rng.random(len(s)) < an["stockout_share"]) & (s["true_baseline"] > 0) & ~planted
        s.loc[stockout, "anomaly"] = "stockout"
        rem_store = rng.choice(stores.loc[stores["open_week"] == 0, "store_id"], size=an["remodel"]["stores"], replace=False)
        y2 = calendar.loc[calendar["data_year"] == 2, "week_id"]
        rem_start = int(rng.integers(y2.min(), y2.max() - an["remodel"]["weeks"]))
        remodel = s["store_id"].isin(rem_store) & s["week_id"].between(rem_start, rem_start + an["remodel"]["weeks"] - 1)
        s.loc[remodel & s["anomaly"].isna() & ~planted, "anomaly"] = "remodel"
    factor = s["anomaly"].map({"stockout": 0.05, "remodel": cfg["anomalies"]["remodel"]["volume_factor"]}).fillna(1.0)
    s["unit_cases"] = (s["expected_uc"] * factor).round(3)
    s = (s.merge(products[["product_id", "unit_case_factor"]], on="product_id")
          .merge(price_cost[["product_id", "week_id", "regular_unit_price"]], on=["product_id", "week_id"])
          .merge(promos[["promo_id", "effective_discount"]], on="promo_id", how="left"))
    s["units"] = np.round(s["unit_cases"] / s["unit_case_factor"]).astype(int)
    s["actual_price"] = (s["regular_unit_price"] * (1 - s["effective_discount"].fillna(0))).round(2)
    s.loc[s["true_baseline"] == 0, ["units", "unit_cases"]] = 0
    return s

sales_full = observed_sales(CFG, rng)
sales_weekly = sales_full[KEYS + ["units", "unit_cases", "actual_price"]]
print(f"sales_weekly rows={len(sales_weekly):,}  total unit cases={sales_weekly['unit_cases'].sum():,.0f}")
display(sales_full["anomaly"].value_counts(dropna=False))
clean = sales_full["anomaly"].isna()
assert np.allclose(sales_full.loc[clean, "unit_cases"], sales_full.loc[clean, "expected_uc"].round(3), atol=1e-3)
assert sales_weekly.notna().all().all() and (sales_weekly["unit_cases"] >= 0).all()
j4 = calendar.query("holiday == 'july_4th' and data_year == 3")["week_id"].item()
display(sales_full.query("store_id == @ex_store and product_id == @ex_pid and week_id >= @j4 - 6 and week_id <= @j4 + 6")
        [["week_id", "true_baseline", "unit_cases", "true_dip", "anomaly"]])

# COMMAND ----------

# DBTITLE 1,Write outputs
# 9. Write outputs (raw = what a bottler's systems would hold; truth = evaluation only)
raw = {
    "dim_bottler":    bottlers,
    "dim_store":      stores[["store_id", "bottler_id", "retailer", "cluster", "open_week"]],
    "dim_product":    products[["product_id", "brand", "version", "category", "pack",
                                "unit_case_factor", "launch_week", "sister_group"]],
    "dim_calendar":   calendar[["week_id", "week_start", "fiscal_year", "week_of_year", "holiday"]],
    "price_cost":     price_cost,
    "promo_calendar": promos.drop(columns=["planted_case", "discount"]),
    "sales_weekly":   sales_weekly,
}
truth = {
    "truth_baseline":       baseline,
    "truth_lift":           lift.merge(promos[["promo_id", "planted_case"]], on="promo_id"),
    "truth_dip":            reductions,
    "truth_cannibalized":   cannib_pairs,
    "truth_anomalies":      sales_full.loc[sales_full["anomaly"].notna(), KEYS + ["anomaly"]],
    "truth_dip_params":     dip_params,
    "truth_product_params": products[["product_id", "beta", "cannib_rate", "dip_pct_low", "dip_pct_high",
                                      "cogs_per_unit_case"]],
    "truth_store_params":   stores[["store_id", "store_size", "price_response"]],
}
LEAK = ("true_", "planted", "beta", "cannib_rate", "dip_pct", "price_response", "store_size")
for name, df in raw.items():
    leaked = [c for c in df.columns if c.startswith(LEAK)]
    assert not leaked, f"truth column leaked into raw table {name}: {leaked}"

def write_tables(tables, root):
    out = []
    for name, df in tables.items():
        folder = os.path.join(root, name)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"{name}.csv")
        df.to_csv(path, index=False)
        out.append({"table": name, "rows": len(df), "cols": df.shape[1], "path": path,
                    "size_mb": round(os.path.getsize(path) / 1e6, 2)})
    return pd.DataFrame(out)

written = pd.concat([write_tables(raw, LANDING).assign(zone="landing"),
                     write_tables(truth, TRUTH).assign(zone="truth")])
with open(os.path.join(TRUTH, "config_used.json"), "w") as f:
    json.dump(CFG, f, indent=2, default=str)
display(written)

# COMMAND ----------

# 10. Validation (true event ROI uses the same formula as D3 promo_roi())
def true_event_roi(cfg):
    pc = price_cost.set_index(["product_id", "week_id"])
    l = lift.join(pc[["price_per_unit_case", "margin_per_unit_case"]], on=["product_id", "week_id"])
    l["promo_cases"] = l["true_baseline"] + l["true_incremental"]
    l["discount_cost"] = (l["promo_cases"] * l["price_per_unit_case"]
                          * l["promo_id"].map(promos.set_index("promo_id")["effective_discount"]))
    ev = l.groupby("promo_id").agg(incremental=("true_incremental", "sum"), promo_cases=("promo_cases", "sum"),
                                   discount_cost=("discount_cost", "sum"), margin=("margin_per_unit_case", "mean"))
    ev = ev.join(promos.set_index("promo_id")[["store_id", "product_id", "end_week", "mechanic",
                                               "effective_discount", "fixed_fees", "planted_case"]])
    w = cfg["promotions"]["post_window_weeks"]
    post = ev[["store_id", "product_id", "end_week"]].reset_index()
    post = post.loc[post.index.repeat(w)].copy()
    post["week_id"] = post["end_week"] + 1 + post.groupby(level=0).cumcount()
    ev["dip"] = (post.merge(reductions[KEYS + ["true_dip"]], on=KEYS, how="left")
                     .groupby("promo_id")["true_dip"].sum())
    can = cannib_pairs.join(pc["margin_per_unit_case"], on=["sister_id", "week_id"])
    can["lost_gp"] = can["true_cannibalized"] * can["margin_per_unit_case"]
    ev["cannibalized"] = can.groupby("promo_id")["true_cannibalized"].sum()
    ev["cannib_gp"] = can.groupby("promo_id")["lost_gp"].sum()
    ev = ev.fillna({"dip": 0.0, "cannibalized": 0.0, "cannib_gp": 0.0})
    ev["net_incremental"] = ev["incremental"] - ev["dip"]
    ev["trade_spend"] = ev["discount_cost"] + ev["fixed_fees"]
    ev["incremental_gp"] = ev["net_incremental"] * ev["margin"] - ev["cannib_gp"]
    ev["incremental_profit"] = ev["incremental_gp"] - ev["trade_spend"]
    ev["roi"] = ev["incremental_profit"] / ev["trade_spend"].where(ev["trade_spend"] > 0)
    return ev.reset_index()

roi = true_event_roi(CFG)
os.makedirs(os.path.join(TRUTH, "truth_promo_roi"), exist_ok=True)
roi.to_csv(os.path.join(TRUTH, "truth_promo_roi", "truth_promo_roi.csv"), index=False)

pr = CFG["promotions"]
normal_roi = roi[roi["planted_case"].isna() & roi["roi"].notna()]
planted = roi[roi["planted_case"] == "losing_holiday"]
water_ids = set(products.query("category == 'water'")["product_id"])
mix = promos.loc[promos["planted_case"].isna(), "mechanic"].value_counts(normalize=True)
share = len(promo_weeks) / active_weeks
counts = promos["planted_case"].value_counts()
pc_cfg = CFG["planted_cases"]
checks = [
    ("53-week year in calendar", "True", str((calendar["week_of_year"] == 53).any()), (calendar["week_of_year"] == 53).any()),
    ("products", "26", str(len(products)), len(products) == 26),
    ("share of active weeks on promo", "20-25%", f"{share:.1%}", pr["share_of_weeks"][0] <= share <= pr["share_of_weeks"][1]),
    ("promo mix within 5 pts of config", str(pr["mechanic_mix"]), str(mix.round(2).to_dict()),
     all(abs(mix.get(k, 0) - v) <= 0.05 for k, v in pr["mechanic_mix"].items())),
    ("water never cannibalized", "0", str(int(cannib_pairs["sister_id"].isin(water_ids).sum())),
     not cannib_pairs["sister_id"].isin(water_ids).any()),
    ("planted edge cases present", str({k: pc_cfg[k] for k in ["promoted_ly_week", "sister_overlap", "overlap_in_post_window"]}),
     str(counts.to_dict()),
     counts.get("promoted_ly", 0) == pc_cfg["promoted_ly_week"] and counts.get("sister_overlap", 0) == pc_cfg["sister_overlap"]
     and counts.get("post_window_overlap", 0) == pc_cfg["overlap_in_post_window"]),
    ("planted holiday promos lose money", "100%", f"{(planted['roi'] < 0).mean():.0%}",
     len(planted) > 0 and bool((planted["roi"] < 0).all())),
    ("normal promos profitable", "30-60%", f"{(normal_roi['roi'] > 0).mean():.1%}",
     0.30 <= (normal_roi["roi"] > 0).mean() <= 0.60),
    ("promos capped at max lift", "< 5%", f"{(lift['true_lift_ratio'] >= pr['max_lift_ratio']).mean():.1%}",
     (lift["true_lift_ratio"] >= pr["max_lift_ratio"]).mean() < 0.05),
    ("weeks scaled by reduction cap", "< 2%", f"{(reductions['reduction_scale'] < 1).mean():.2%}",
     (reductions["reduction_scale"] < 1).mean() < 0.02),
]
summary = pd.DataFrame(checks, columns=["check", "expected", "actual", "pass"])
display(summary)

roi["discount_band"] = pd.cut(roi["effective_discount"], [-0.01, 0.0, 0.15, 0.25, 0.35, 0.6],
                              labels=["display only", "<=15%", "15-25%", "25-35%", ">35%"])
display(roi[roi["planted_case"].isna()].merge(products[["product_id", "pack"]])
        .pivot_table(index="pack", columns="discount_band", values="roi",
                     aggfunc=lambda x: (x > 0).mean(), observed=False).round(2))
display(planted.merge(products[["product_id", "pack"]])[["promo_id", "store_id", "pack", "effective_discount",
        "incremental", "dip", "cannibalized", "trade_spend", "incremental_profit", "roi"]].head(10).round(2))
if not summary["pass"].all():
    print("Some checks failed. Tune config.yaml (discount_range, cogs_uc, beta, share_of_weeks) and re-run.")
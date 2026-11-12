# Databricks notebook source
# /// script
# [tool.databricks.environment]
# environment_version = "6"
# ///
# MAGIC %pip install lightgbm
# MAGIC %restart_python

# COMMAND ----------

# MAGIC %md
# MAGIC # 03_train_lift_models — D2 lift model + D3 planned ROI
# MAGIC Naive vs. log-log vs. LightGBM on one time-based holdout; champion rule from `DECISIONS.md` D2. Record outputs in `EVIDENCE.md` (E-03xx).

# COMMAND ----------

# 0. Setup and features (one row per promo, from the gold tables)
import numpy as np, pandas as pd, lightgbm as lgb, mlflow
from sklearn.linear_model import LinearRegression
CAT, SCH = 'serverless_stable_lsb_catalog', 'promo_copilot'
spark.sql(f'USE CATALOG {CAT}'); spark.sql(f'USE SCHEMA {SCH}')
mlflow.set_registry_uri('databricks-uc')
df = spark.sql('''
SELECT n.promo_id, n.store_id, n.product_id, n.start_week, n.end_week - n.start_week + 1 AS duration, n.mechanic,
  n.effective_discount, CAST(n.display AS INT) display, CAST(n.feature AS INT) feature, n.fixed_fees, p.pack, p.category,
  st.retailer, st.cluster, n.promo_cases, n.promo_baseline, n.gross_lift, n.net_lift,
  CASE WHEN c.holiday IS NOT NULL THEN 1 ELSE 0 END holiday_week, c.week_of_year,
  (SELECT COUNT(*) FROM silver_promo_calendar q WHERE q.store_id = n.store_id AND q.product_id = n.product_id
     AND q.start_week < n.start_week AND q.start_week >= n.start_week - 13) AS promos_last_13w,
  r.roi AS measured_roi, r.cannibalized_cases
FROM gold_promo_net_lift n JOIN silver_product p USING (product_id) JOIN silver_store st USING (store_id)
JOIN silver_calendar c ON c.week_id = n.start_week LEFT JOIN gold_promo_roi r USING (promo_id)
WHERE n.promo_baseline > 0 AND n.start_week >= 9''').toPandas()
df['lift_ratio'] = df.promo_cases / df.promo_baseline
df = df[df.lift_ratio.between(0.05, 10)].copy()
df['log_lift'] = np.log(df.lift_ratio); df['log_price'] = np.log(1 - df.effective_discount.clip(0, 0.95))
CATS = ['pack', 'retailer', 'mechanic', 'category']
CODES = {c: sorted(df[c].astype(str).unique()) for c in CATS}   # fixed integer codes so the served model gets plain ints
for c in CATS: df[c + '_code'] = df[c].astype(str).map({v: i for i, v in enumerate(CODES[c])}).astype(int)
FEATS = ['effective_discount', 'display', 'feature', 'duration', 'holiday_week', 'week_of_year', 'cluster', 'promos_last_13w'] + [c + '_code' for c in CATS]
train, val, test = df[df.start_week < 105], df[df.start_week.between(105, 117)], df[df.start_week >= 118]
print(f'promos: train {len(train):,} | validation {len(val):,} | test {len(test):,} (weeks 118-156)')

# COMMAND ----------

# 1. Three models
naive_map = train.groupby(['mechanic', 'pack']).lift_ratio.mean()
def naive(x): return np.array([naive_map.get((m, p), train.lift_ratio.mean()) for m, p in zip(x['mechanic'], x['pack'])])

def design(x):
    X = pd.DataFrame({'log_price': x['log_price'], 'display': x['display'], 'feature': x['feature'],
                      'holiday': x['holiday_week'], 'fatigue': x['promos_last_13w'], 'dur': x['duration']})
    for col in ['pack', 'retailer', 'mechanic']:
        X = X.join(pd.get_dummies(x[col].astype(str), prefix=col, drop_first=True).astype(float))
    for p in sorted(df['pack'].astype(str).unique()):
        X[f'log_price_x_{p}'] = x['log_price'] * (x['pack'].astype(str) == p)
    return X.astype(float)
Xtr = design(train); lr = LinearRegression().fit(Xtr, train.log_lift)
smear_lr = np.mean(np.exp(train.log_lift - lr.predict(Xtr)))
def loglog(x): return np.exp(lr.predict(design(x).reindex(columns=Xtr.columns, fill_value=0))) * smear_lr

params = dict(objective='regression', learning_rate=0.05, num_leaves=31, min_data_in_leaf=50, feature_fraction=0.9,
              monotone_constraints=[1 if f == 'effective_discount' else 0 for f in FEATS], verbose=-1, seed=42)
CF = [c + '_code' for c in CATS]
dtr = lgb.Dataset(train[FEATS], train.log_lift, categorical_feature=CF)
dva = lgb.Dataset(val[FEATS], val.log_lift, categorical_feature=CF, reference=dtr)
gbm = lgb.train(params, dtr, 2000, valid_sets=[dva], callbacks=[lgb.early_stopping(100, verbose=False)])
smear_g = np.mean(np.exp(train.log_lift - gbm.predict(train[FEATS], num_iteration=gbm.best_iteration)))
def lightgbm(x): return np.exp(gbm.predict(x[FEATS], num_iteration=gbm.best_iteration)) * smear_g
print('LightGBM rounds:', gbm.best_iteration, '| log-log price coefficients:',
      {k: round(v, 2) for k, v in zip(Xtr.columns, lr.coef_) if 'log_price' in k})

# COMMAND ----------

# 2. Holdout evaluation: lift WAPE, bias, ROI sign accuracy (planned ROI uses the same D3 formula as promo_roi())
econ = spark.sql('''SELECT n.promo_id, AVG(g.margin_per_unit_case) margin, AVG(g.price_per_unit_case) price_uc
  FROM gold_promo_net_lift n JOIN gold_sales_weekly g ON g.store_id = n.store_id AND g.product_id = n.product_id
  AND g.week_id BETWEEN n.start_week AND n.end_week GROUP BY n.promo_id''').toPandas()
te = test.merge(econ, on='promo_id')
dip_share = {p: g.eval('gross_lift - net_lift').clip(lower=0).sum() / g.gross_lift.clip(lower=0).sum()
             for p, g in train.groupby('pack')}
cann_rate = {p: g.cannibalized_cases.fillna(0).sum() / g.gross_lift.clip(lower=0).sum()
             for p, g in train.groupby('pack')}
def planned_roi(ratio, x):
    pk = x['pack'].astype(str); gross = (ratio - 1) * x['promo_baseline'].values
    net = gross * (1 - pk.map(dip_share).astype(float).values)
    cann = np.clip(gross, 0, None) * pk.map(cann_rate).fillna(0).astype(float).values
    spend = x['effective_discount'].values * x['price_uc'].values * x['promo_baseline'].values * ratio + x['fixed_fees'].values
    return (net * x['margin'].values - cann * x['margin'].values - spend) / np.where(spend > 0, spend, np.nan)
rows = []
for name, f in [('naive', naive), ('log-log', loglog), ('lightgbm', lightgbm)]:
    ratio = f(te); inc = (ratio - 1) * te.promo_baseline.values; act = te.gross_lift.values
    roi = planned_roi(ratio, te); ok = ~np.isnan(roi) & te.measured_roi.notna().values
    rows.append({'model': name, 'lift_wape': np.abs(inc - act).sum() / np.abs(act).sum(),
                 'bias': (inc - act).sum() / act.sum(),
                 'roi_sign_accuracy': ((roi[ok] > 0) == (te.measured_roi.values[ok] > 0)).mean()})
results = pd.DataFrame(rows).round(3); display(results)
r = results.set_index('model')
champion = 'lightgbm' if (r.loc['lightgbm', 'lift_wape'] < r.loc['log-log', 'lift_wape']
                          and r.loc['lightgbm', 'roi_sign_accuracy'] >= r.loc['log-log', 'roi_sign_accuracy'] - 0.005) else 'log-log'
print('Champion by D2 rule:', champion)

# COMMAND ----------

# 3. Explainability: top-3 drivers per promo (LightGBM contributions, as % lift)
contrib = gbm.predict(te[FEATS].head(5), num_iteration=gbm.best_iteration, pred_contrib=True)
for pid, row in zip(te.promo_id.head(5), contrib):
    top = sorted(zip(FEATS, row[:-1]), key=lambda t: -abs(t[1]))[:3]
    print(pid, [f"{f.replace('_code', '')} {np.exp(v) - 1:+.0%}" for f, v in top])
imp = pd.Series(gbm.feature_importance('gain'), index=[f.replace('_code', '') for f in FEATS]); display((imp / imp.sum()).sort_values(ascending=False).round(3))

# COMMAND ----------

# 4. Log both models to MLflow and register in Unity Catalog; alias by the champion rule
from mlflow.models import infer_signature
with mlflow.start_run(run_name='d2_lift_models') as run:
    mlflow.log_params({'train_weeks': '9-104', 'val_weeks': '105-117', 'test_weeks': '118-156', 'gbm_rounds': gbm.best_iteration})
    mlflow.log_dict({'codes': CODES, 'smear': float(smear_g), 'dip_share': {k: float(v) for k, v in dip_share.items()},
                     'cann_rate': {k: float(v) for k, v in cann_rate.items()}}, 'serving_config.json')
    for m in rows: mlflow.log_metrics({f"{m['model'].replace('-', '')}_{k}": float(v) for k, v in m.items() if k != 'model'})
    sig_g = infer_signature(te[FEATS].astype(float).head(50), gbm.predict(te[FEATS].head(50)))
    mlflow.lightgbm.log_model(gbm, name='lift_lgbm', signature=sig_g, input_example=te[FEATS].astype(float).head(3),
                              registered_model_name=f'{CAT}.{SCH}.lift_lgbm')
    Xs = design(te).reindex(columns=Xtr.columns, fill_value=0)
    mlflow.sklearn.log_model(lr, name='lift_loglog', signature=infer_signature(Xs.head(50), lr.predict(Xs.head(50))),
                             input_example=Xs.head(3), registered_model_name=f'{CAT}.{SCH}.lift_loglog')
client = mlflow.MlflowClient()
for name in ['lift_lgbm', 'lift_loglog']:
    v = max(int(x.version) for x in client.search_model_versions(f"name='{CAT}.{SCH}.{name}'"))
    alias = 'champion' if (name == 'lift_lgbm') == (champion == 'lightgbm') else 'challenger'
    client.set_registered_model_alias(f'{CAT}.{SCH}.{name}', alias, v)
    print(f'{name} v{v} -> @{alias}')
print('MLflow run:', run.info.run_id)
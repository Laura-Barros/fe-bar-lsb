import os, json, math, streamlit as st, psycopg, pandas as pd
from databricks.sdk import WorkspaceClient

st.set_page_config(page_title="Promo Planner", layout="wide")
st.title("Promo Lift & ROI Copilot")

PG_ENDPOINT = os.environ.get("PG_ENDPOINT", "projects/promo-copilot/branches/production/endpoints/primary")

@st.cache_resource
def get_ws():
  return WorkspaceClient()

@st.cache_resource(ttl=3000)  # Lakebase OAuth tokens expire after ~1h; reconnect with a fresh one
def get_db():
  token = get_ws().api_client.do("POST", "/api/2.0/postgres/credentials", body={"endpoint": PG_ENDPOINT})["token"]
  return psycopg.connect(
    host=os.environ["PGHOST"], dbname=os.environ.get("PGDATABASE","databricks_postgres"),
    user=os.environ["PGUSER"], password=token,
    port=int(os.environ.get("PGPORT","5432")), sslmode="require",
    options="-c search_path=promo_copilot -c app.bottler_id=" + os.environ.get("BOTTLER_ID","*"))

ws = get_ws()

def live_db():
  """Return a working Lakebase connection; reconnect if the cached one was closed (idle timeout, scale-to-zero, expired token)."""
  conn = get_db()
  try:
    if conn.closed or conn.broken:
      raise psycopg.OperationalError("closed")
    conn.execute("SELECT 1"); conn.rollback()
  except Exception:
    get_db.clear()
    conn = get_db()
  return conn

db = live_db()
CAT, SCH = "serverless_stable_lsb_catalog", "promo_copilot"

# Served champion model (lift_lgbm@champion, v1) and the constants logged with its MLflow run (serving_config.json)
MODEL_ENDPOINT = os.environ.get("MODEL_ENDPOINT", "promo-lift-champion")
MODEL_NAME, MODEL_VERSION = "lift_lgbm", "1"
CODES = {"pack": ["12pk_can","20oz","24pk","2l_bottle","6pk_mini"], "retailer": ["club","convenience","grocery","mass"],
         "mechanic": ["bogo","display_only","multibuy","tpr"], "category": ["sparkling","water"]}
SMEAR = 1.0208870855555536
DIP_SHARE = {"12pk_can": 0.30684, "20oz": 0.15585, "24pk": 0.21099, "2l_bottle": 0.25331, "6pk_mini": 0.21905}
CANN_RATE = {"12pk_can": 0.12128, "20oz": 0.09476, "24pk": 0.0, "2l_bottle": 0.11776, "6pk_mini": 0.11250}
PLAN_WEEK, PLAN_WEEK_OF_YEAR = 141, 38   # first planning week after the history; not a holiday week

def run_sql(statement):
  """Run a warehouse query; return (rows, error_message). Never raises on empty/failed results."""
  r = ws.statement_execution.execute_statement(
    warehouse_id=os.environ.get("WAREHOUSE_ID",""), catalog=CAT, schema=SCH,
    statement=statement, wait_timeout="50s")
  if r.status and r.status.state and r.status.state.value != "SUCCEEDED":
    msg = r.status.error.message if r.status.error else r.status.state.value
    return [], msg
  return (r.result.data_array if r.result and r.result.data_array else []), None

def predict_lift(pack, category, retailer, discount, display, feature, weeks):
  """Call the served lift_lgbm endpoint. Returns (lift_ratio, error_message)."""
  rec = {"effective_discount": discount, "display": int(display), "feature": int(feature), "duration": weeks,
         "holiday_week": 0, "week_of_year": PLAN_WEEK_OF_YEAR, "cluster": 2, "promos_last_13w": 2,  # typical store/fatigue
         "pack_code": CODES["pack"].index(pack), "retailer_code": CODES["retailer"].index(retailer),
         "mechanic_code": CODES["mechanic"].index("tpr"), "category_code": CODES["category"].index(category)}
  try:
    out = ws.api_client.do("POST", f"/serving-endpoints/{MODEL_ENDPOINT}/invocations", body={"dataframe_records": [rec]})
    return math.exp(float(out["predictions"][0])) * SMEAR, None
  except Exception as e:
    return None, str(e)

products, products_err = run_sql("SELECT product_id, brand, version, pack, category FROM silver_product")
if products_err:
  st.error(f"Could not load the product list: {products_err}")
cols = ["product_id","brand","version","pack","category"]
products = pd.DataFrame(products, columns=cols) if products else pd.DataFrame(columns=cols)

with st.sidebar:
  st.header("New promo")
  prod = st.selectbox("Product", products.apply(lambda r: f"{r.brand} {r.version} {r.pack}", axis=1) if len(products) else [])
  labels = products.apply(lambda r: f"{r.brand} {r.version} {r.pack}", axis=1).tolist() if len(products) else []
  prow = products.iloc[labels.index(prod)] if prod else None
  pid = prow.product_id if prod else None
  discount = st.slider("Discount %", 5, 40, 20) / 100
  display = st.checkbox("Display", True)
  feature = st.checkbox("Feature ad")
  weeks = st.slider("Duration (weeks)", 1, 2, 1)
  retailer = st.selectbox("Retailer", ["grocery","mass","club","convenience"])
  bottler = st.selectbox("Bottler", ["B_NORTH","B_SOUTH"])
  score = st.button("Score promo")

if score and pid:
  # In production this calls the serving endpoint; for the demo we score via SQL
  result, err = run_sql(f"""SELECT AVG(baseline) bl, AVG(margin_per_unit_case) m, AVG(price_per_unit_case) p
      FROM gold_baseline b JOIN gold_sales_weekly g USING(store_id, product_id, week_id)
      WHERE product_id='{pid}' AND baseline IS NOT NULL AND week_id > 140""")
  st.session_state.pop("scored", None)
  st.session_state.pop("saved_msg", None)
  if err:
    st.error(f"Scoring query failed: {err}")
  elif not result or any(x is None for x in result[0]):
    st.warning(f"No recent sales history found for {prod}, so it can't be scored. "
               "This can also happen if the app has no bottler access mapped in bottler_access.")
  else:
    bl, margin, price_uc = [float(x) for x in result[0]]
    lift_ratio, merr = predict_lift(prow.pack, prow.category, retailer, discount, display, feature, weeks)
    if merr:
      st.error(f"Model endpoint '{MODEL_ENDPOINT}' did not return a prediction. If it was idle it may be starting "
               f"(scale-to-zero); wait a minute and score again. Details: {merr[:300]}")
    else:
      fees = (15 if display else 0) + (25 if feature else 0)
      pred_cases = lift_ratio * bl
      spend = discount * price_uc * pred_cases + fees
      gross = (lift_ratio - 1) * bl
      net = gross * (1 - DIP_SHARE[prow.pack])                          # post-promo dip, per pack (D3)
      cann = max(gross, 0) * CANN_RATE[prow.pack]                       # sister-pack cannibalization, per pack (D3)
      gp = net * margin - cann * margin
      roi = (gp - spend) / spend if spend > 0 else 0
      # Keep the result (and the inputs it was scored with) so the Save button works on the next rerun
      st.session_state["scored"] = dict(prod=prod, pid=pid, discount=discount, display=display, feature=feature,
        weeks=weeks, retailer=retailer, bottler=bottler, lift_ratio=lift_ratio, pred_cases=pred_cases,
        spend=spend, roi=roi, profit=gp - spend)

sc = st.session_state.get("scored")
if sc:
  st.subheader(f"Predicted lift & ROI: {sc['prod']}")
  c1, c2, c3 = st.columns(3)
  c1.metric("Predicted lift", f"+{(sc['lift_ratio']-1)*100:.0f}%")
  c2.metric("ROI", f"{sc['roi']*100:.0f}%", delta="profitable" if sc["roi"] > 0 else "unprofitable", delta_color="normal" if sc["roi"] > 0 else "inverse")
  c3.metric("Trade spend", f"${sc['spend']:,.0f}")
  st.caption(f"Lift from {MODEL_NAME} v{MODEL_VERSION} @champion via serving endpoint '{MODEL_ENDPOINT}'.")
  if st.button("Save to Lakebase"):
    try:
      db = live_db()
      cur = db.cursor()
      cur.execute("INSERT INTO promo_scenario (bottler_id, retailer, name) VALUES (%s,%s,%s) RETURNING scenario_id",
        (sc["bottler"], sc["retailer"], f"{sc['prod']} {sc['discount']*100:.0f}% off"))
      sid = str(cur.fetchone()[0])
      cur.execute("""INSERT INTO promo_scenario_line (scenario_id, product_id, start_week, end_week, mechanic,
        effective_discount, display, feature, predicted_lift_ratio, predicted_cases, roi, incremental_profit,
        model_name, model_version, scored_at)
        VALUES (%s,%s,%s,%s,'tpr',%s,%s,%s,%s,%s,%s,%s,%s,%s,now())""",
        (sid, sc["pid"], PLAN_WEEK, PLAN_WEEK + sc["weeks"] - 1, sc["discount"], sc["display"], sc["feature"],
         sc["lift_ratio"], sc["pred_cases"], sc["roi"], sc["profit"], MODEL_NAME, MODEL_VERSION))
      db.commit()
      st.success(f"Saved scenario {sid[:8]}...")
    except Exception as e:
      db.rollback()  # keep the cached connection usable after a failed insert
      st.error(f"Could not save scenario: {e}")

st.subheader("Saved scenarios")
try:
  cur = live_db().cursor()
  cur.execute("SELECT scenario_id, bottler_id, retailer, name, status, version, created_at FROM promo_scenario ORDER BY created_at DESC LIMIT 20")
  scenarios = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
  st.dataframe(scenarios)
except Exception as e:
  st.error(f"Could not load saved scenarios: {e}")

import os, json, streamlit as st, psycopg, pandas as pd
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

db = get_db(); ws = get_ws()
CAT, SCH = "serverless_stable_lsb_catalog", "promo_copilot"

def run_sql(statement):
  """Run a warehouse query; return (rows, error_message). Never raises on empty/failed results."""
  r = ws.statement_execution.execute_statement(
    warehouse_id=os.environ.get("WAREHOUSE_ID",""), catalog=CAT, schema=SCH,
    statement=statement, wait_timeout="50s")
  if r.status and r.status.state and r.status.state.value != "SUCCEEDED":
    msg = r.status.error.message if r.status.error else r.status.state.value
    return [], msg
  return (r.result.data_array if r.result and r.result.data_array else []), None

products, products_err = run_sql("SELECT product_id, brand, version, pack FROM silver_product")
if products_err:
  st.error(f"Could not load the product list: {products_err}")
cols = ["product_id","brand","version","pack"]
products = pd.DataFrame(products, columns=cols) if products else pd.DataFrame(columns=cols)

with st.sidebar:
  st.header("New promo")
  prod = st.selectbox("Product", products.apply(lambda r: f"{r.brand} {r.version} {r.pack}", axis=1) if len(products) else [])
  pid = products.iloc[products.apply(lambda r: f"{r.brand} {r.version} {r.pack}", axis=1).tolist().index(prod)].product_id if prod else None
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
    lift_ratio = (1 - discount) ** -2.5  # placeholder; real app calls the endpoint
    pred_cases = lift_ratio * bl
    spend = discount * price_uc * pred_cases + (15 if display else 0) + (25 if feature else 0)
    net = (lift_ratio - 1) * bl * 0.8  # rough net after dip
    gp = net * margin - net * 0.12 * margin  # rough cannibalization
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
  if st.button("Save to Lakebase"):
    try:
      cur = db.cursor()
      cur.execute("INSERT INTO promo_scenario (bottler_id, retailer, name) VALUES (%s,%s,%s) RETURNING scenario_id",
        (sc["bottler"], sc["retailer"], f"{sc['prod']} {sc['discount']*100:.0f}% off"))
      sid = str(cur.fetchone()[0])
      cur.execute("""INSERT INTO promo_scenario_line (scenario_id, product_id, start_week, end_week, mechanic,
        effective_discount, display, feature, predicted_lift_ratio, predicted_cases, roi, incremental_profit,
        model_name, model_version, scored_at)
        VALUES (%s,%s,140,%s,'tpr',%s,%s,%s,%s,%s,%s,%s,'lift_lgbm','1',now())""",
        (sid, sc["pid"], 140 + sc["weeks"] - 1, sc["discount"], sc["display"], sc["feature"],
         sc["lift_ratio"], sc["pred_cases"], sc["roi"], sc["profit"]))
      db.commit()
      st.success(f"Saved scenario {sid[:8]}...")
    except Exception as e:
      db.rollback()  # keep the cached connection usable after a failed insert
      st.error(f"Could not save scenario: {e}")

st.subheader("Saved scenarios")
scenarios = pd.read_sql("SELECT scenario_id, bottler_id, retailer, name, status, version, created_at FROM promo_scenario ORDER BY created_at DESC LIMIT 20", db)
st.dataframe(scenarios)

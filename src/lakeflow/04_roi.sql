-- D3 actual ROI. Needs serverless_stable_lsb_catalog.promo_copilot.promo_roi() (src/uc/01_promo_roi.sql) before the run.
-- Cannibalization: same-brand sister shortfall vs. D1 baseline in clean weeks, minus the noise floor seen when no
-- same-brand promo runs (E-0301: the raw shortfall overstated cannibalization 2.4x), shared across that week's promos.

CREATE OR REFRESH PRIVATE MATERIALIZED VIEW brand_week AS
WITH w AS (
  SELECT b.store_id, p.sister_group, b.week_id, b.on_promo, b.baseline, b.unit_cases,
    COALESCE(MAX(CAST(b.on_promo AS INT)) OVER (PARTITION BY b.store_id, b.product_id ORDER BY b.week_id
      ROWS BETWEEN 2 PRECEDING AND 1 PRECEDING), 0) = 1 AS post_win
  FROM gold_baseline b JOIN silver_product p USING (product_id)
  WHERE p.sister_group <> 'SG_NONE' AND b.baseline IS NOT NULL)
SELECT store_id, sister_group, week_id,
  SUM(CASE WHEN NOT on_promo AND NOT post_win THEN baseline - unit_cases END) AS short,
  SUM(CASE WHEN NOT on_promo AND NOT post_win THEN baseline END) AS base,
  MAX(CAST(on_promo AS INT)) = 1 AS any_promo
FROM w GROUP BY store_id, sister_group, week_id;

CREATE OR REFRESH MATERIALIZED VIEW gold_promo_cannibalization
COMMENT 'D3: cannibalized unit cases per promo (noise-floor corrected).'
AS WITH floor AS (
  SELECT sister_group, SUM(short) / SUM(base) AS floor_rate FROM brand_week WHERE NOT any_promo AND base > 0 GROUP BY 1),
excess AS (
  SELECT w.store_id, w.sister_group, w.week_id, GREATEST(0, w.short - f.floor_rate * w.base) AS excess
  FROM brand_week w JOIN floor f USING (sister_group) WHERE w.any_promo AND w.base > 0),
pw AS (
  SELECT n.promo_id, n.store_id, p.sister_group, b.week_id, GREATEST(b.unit_cases - b.baseline, 0) AS wk_lift
  FROM gold_promo_net_lift n JOIN silver_product p ON p.product_id = n.product_id
  JOIN gold_baseline b ON b.store_id = n.store_id AND b.product_id = n.product_id AND b.week_id BETWEEN n.start_week AND n.end_week
  WHERE p.sister_group <> 'SG_NONE'),
shares AS (
  SELECT pw.promo_id, e.excess * pw.wk_lift
    / NULLIF(SUM(pw.wk_lift) OVER (PARTITION BY pw.store_id, pw.sister_group, pw.week_id), 0) AS cannib
  FROM pw JOIN excess e USING (store_id, sister_group, week_id))
SELECT promo_id, SUM(cannib) AS cannibalized_cases FROM shares GROUP BY promo_id;

CREATE OR REFRESH MATERIALIZED VIEW gold_promo_roi
WITH ROW FILTER serverless_stable_lsb_catalog.promo_copilot.bottler_filter ON (bottler_id)
COMMENT 'D3: actual ROI per promo event (synthetic).'
AS WITH econ AS (
  SELECT n.promo_id, AVG(g.margin_per_unit_case) AS margin, AVG(g.price_per_unit_case) AS price_uc,
    MAX(CASE WHEN g.holiday IS NOT NULL THEN 1 ELSE 0 END) AS holiday_promo
  FROM gold_promo_net_lift n JOIN gold_sales_weekly g
    ON g.store_id = n.store_id AND g.product_id = n.product_id AND g.week_id BETWEEN n.start_week AND n.end_week
  GROUP BY n.promo_id),
x AS (
  SELECT n.*, p.brand, p.pack, e.holiday_promo, e.margin,
    LEAST(COALESCE(c.cannibalized_cases, 0), GREATEST(n.gross_lift, 0)) AS cannibalized_cases,
    serverless_stable_lsb_catalog.promo_copilot.promo_roi(n.net_lift, LEAST(COALESCE(c.cannibalized_cases, 0), GREATEST(n.gross_lift, 0)), n.promo_cases,
      n.effective_discount * e.price_uc, n.fixed_fees, e.margin, e.margin) AS r
  FROM gold_promo_net_lift n JOIN econ e USING (promo_id) JOIN silver_product p USING (product_id)
  LEFT JOIN gold_promo_cannibalization c USING (promo_id)
  WHERE n.promo_baseline > 0)
SELECT promo_id, bottler_id, store_id, product_id, brand, pack, start_week, end_week, mechanic, effective_discount,
  display, feature, holiday_promo, promo_cases, promo_baseline, gross_lift, post_dip, net_lift, cannibalized_cases,
  r.trade_spend, r.incremental_gp, r.incremental_profit, r.roi, r.roi > 0 AS profitable
FROM x;

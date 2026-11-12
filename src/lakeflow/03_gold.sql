-- Gold: analysis-ready tables, bottler row filter on everything analysts and Genie query.
-- D1 (updated after testing, E-0202): baseline = trailing 8 clean-week average x last year's category holiday index;
-- net lift = gross lift - 2-week post-promo dip.

CREATE OR REFRESH MATERIALIZED VIEW gold_sales_weekly (
  CONSTRAINT has_volume EXPECT (unit_cases IS NOT NULL)
) WITH ROW FILTER serverless_stable_lsb_catalog.promo_copilot.bottler_filter ON (bottler_id)
COMMENT 'Store x product x week sales with promo flags, price and margin (synthetic).'
AS SELECT s.store_id, st.bottler_id, st.retailer, st.cluster, s.product_id, p.brand, p.version, p.category, p.pack,
  p.sister_group, s.week_id, c.week_start, c.fiscal_year, c.week_of_year, c.holiday, s.units, s.unit_cases,
  s.actual_price, pc.price_per_unit_case, pc.margin_per_unit_case, pr.promo_id, pr.promo_id IS NOT NULL AS on_promo
FROM silver_sales_weekly s
JOIN silver_store st USING (store_id)
JOIN silver_product p USING (product_id)
JOIN silver_calendar c USING (week_id)
JOIN silver_price_cost pc USING (product_id, week_id)
LEFT JOIN silver_promo_calendar pr
  ON pr.store_id = s.store_id AND pr.product_id = s.product_id AND s.week_id BETWEEN pr.start_week AND pr.end_week;

-- Clean week = not on promo and not in a 2-week post-promo window.
CREATE OR REFRESH PRIVATE MATERIALIZED VIEW sales_clean AS
SELECT *, AVG(CASE WHEN NOT not_clean THEN unit_cases END) OVER (PARTITION BY store_id, product_id ORDER BY week_id
  ROWS BETWEEN 8 PRECEDING AND 1 PRECEDING) AS clean_avg_8
FROM (SELECT store_id, product_id, bottler_id, category, week_id, fiscal_year, holiday, unit_cases, on_promo,
  on_promo OR COALESCE(MAX(CAST(on_promo AS INT)) OVER (PARTITION BY store_id, product_id ORDER BY week_id
    ROWS BETWEEN 2 PRECEDING AND 1 PRECEDING), 0) = 1 AS not_clean
  FROM gold_sales_weekly);

-- Holiday uplift per category x holiday x year, pooled over all clean store-product holiday weeks.
CREATE OR REFRESH MATERIALIZED VIEW gold_holiday_index
COMMENT 'D1: clean holiday-week volume / trailing 8 clean-week average, by category, holiday and year.'
AS SELECT category, holiday, fiscal_year,
  SUM(unit_cases) / NULLIF(SUM(clean_avg_8), 0) AS holiday_index, COUNT(*) AS clean_weeks
FROM sales_clean WHERE holiday IS NOT NULL AND NOT not_clean AND clean_avg_8 IS NOT NULL
GROUP BY category, holiday, fiscal_year;

CREATE OR REFRESH MATERIALIZED VIEW gold_baseline
WITH ROW FILTER serverless_stable_lsb_catalog.promo_copilot.bottler_filter ON (bottler_id)
COMMENT 'D1 baseline per store x product x week, with method flag.'
AS SELECT s.store_id, s.product_id, s.bottler_id, s.week_id, s.holiday, s.unit_cases, s.on_promo,
  CASE WHEN s.clean_avg_8 IS NULL THEN 'no_history'
       WHEN s.holiday IS NULL THEN 'rolling8'
       WHEN i.holiday_index IS NULL THEN 'rolling8_no_ly_index'
       ELSE 'rolling8_x_holiday_index' END AS baseline_method,
  COALESCE(i.holiday_index, 1.0) AS holiday_index,
  s.clean_avg_8 * CASE WHEN s.holiday IS NULL THEN 1.0 ELSE COALESCE(i.holiday_index, 1.0) END AS baseline
FROM sales_clean s
LEFT JOIN gold_holiday_index i
  ON i.category = s.category AND i.holiday = s.holiday AND i.fiscal_year = s.fiscal_year - 1;

CREATE OR REFRESH MATERIALIZED VIEW gold_promo_net_lift
WITH ROW FILTER serverless_stable_lsb_catalog.promo_copilot.bottler_filter ON (bottler_id)
COMMENT 'D1 per-promo gross lift, 2-week post-promo dip and net lift (unit cases).'
AS WITH promo_wk AS (
  SELECT p.promo_id, b.bottler_id, SUM(b.unit_cases) AS promo_cases, SUM(b.baseline) AS promo_baseline
  FROM silver_promo_calendar p JOIN gold_baseline b
    ON b.store_id = p.store_id AND b.product_id = p.product_id AND b.week_id BETWEEN p.start_week AND p.end_week
  GROUP BY p.promo_id, b.bottler_id),
post AS (
  SELECT p.promo_id, SUM(GREATEST(0, b.baseline - b.unit_cases)) AS post_dip,
    MAX(CAST(b.on_promo AS INT)) = 1 AS overlap_in_post_window
  FROM silver_promo_calendar p JOIN gold_baseline b
    ON b.store_id = p.store_id AND b.product_id = p.product_id AND b.week_id BETWEEN p.end_week + 1 AND p.end_week + 2
  GROUP BY p.promo_id)
SELECT p.*, w.bottler_id, w.promo_cases, w.promo_baseline, w.promo_cases - w.promo_baseline AS gross_lift,
  CASE WHEN post.overlap_in_post_window THEN 0 ELSE COALESCE(post.post_dip, 0) END AS post_dip,
  w.promo_cases - w.promo_baseline - CASE WHEN post.overlap_in_post_window THEN 0 ELSE COALESCE(post.post_dip, 0) END AS net_lift,
  w.promo_cases / NULLIF(w.promo_baseline, 0) AS lift_ratio, COALESCE(post.overlap_in_post_window, false) AS overlap_in_post_window
FROM silver_promo_calendar p JOIN promo_wk w USING (promo_id) LEFT JOIN post USING (promo_id);

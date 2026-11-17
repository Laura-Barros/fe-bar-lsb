-- Run in the SQL editor AFTER the pipeline run; results are recorded in EVIDENCE.md (E-0203, E-0702).
USE CATALOG serverless_stable_lsb_catalog;
USE SCHEMA promo_copilot;

-- 1. Row counts per layer
SELECT 'bronze_sales_weekly' t, COUNT(*) n FROM bronze_sales_weekly UNION ALL
SELECT 'silver_sales_weekly', COUNT(*) FROM silver_sales_weekly UNION ALL
SELECT 'silver_promo_calendar', COUNT(*) FROM silver_promo_calendar UNION ALL
SELECT 'gold_sales_weekly', COUNT(*) FROM gold_sales_weekly UNION ALL
SELECT 'gold_baseline', COUNT(*) FROM gold_baseline UNION ALL
SELECT 'gold_promo_net_lift', COUNT(*) FROM gold_promo_net_lift;

-- 2. D1 baseline vs. the generator's true baseline (weeks 65+)
WITH t AS (SELECT CAST(store_id AS STRING) store_id, CAST(product_id AS STRING) product_id,
  CAST(week_id AS INT) week_id, CAST(true_baseline AS DOUBLE) true_baseline
  FROM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/truth/truth_baseline/', format => 'csv', header => true))
SELECT b.baseline_method, COUNT(*) n,
  ROUND(SUM(ABS(b.baseline - t.true_baseline)) / SUM(t.true_baseline), 3) wape,
  ROUND(SUM(b.baseline - t.true_baseline) / SUM(t.true_baseline), 3) bias
FROM gold_baseline b JOIN t USING (store_id, product_id, week_id)
WHERE b.week_id >= 65 AND t.true_baseline > 0 AND b.baseline IS NOT NULL
GROUP BY ROLLUP (b.baseline_method) ORDER BY 1;

-- 3. Row filter test: map a test group/user to one bottler, then query as that principal
-- INSERT INTO bottler_access VALUES ('<colleague_or_test_user_email>', 'B_NORTH');
-- As that user: SELECT bottler_id, COUNT(*) FROM gold_sales_weekly GROUP BY 1;  -- expect only B_NORTH

-- 4. Phase 03: actual ROI summary by pack (after src/lakeflow/04_roi.sql runs)
SELECT pack, COUNT(*) promos, ROUND(AVG(CAST(profitable AS INT)), 3) share_profitable, ROUND(MEDIAN(roi), 3) median_roi,
  ROUND(SUM(incremental_profit), 0) total_incremental_profit, ROUND(SUM(trade_spend), 0) total_trade_spend
FROM gold_promo_roi GROUP BY ROLLUP (pack) ORDER BY 1;

-- 5. Executive view (D6, E-0702): trade spend, spend on promos that lost money, net result, by fiscal year
SELECT COALESCE(CAST(c.fiscal_year AS STRING), 'all years') fiscal_year, COUNT(*) promos,
  ROUND(SUM(r.trade_spend), 0) trade_spend,
  ROUND(SUM(CASE WHEN r.roi <= 0 THEN r.trade_spend ELSE 0 END), 0) spend_on_losing_promos,
  ROUND(SUM(CASE WHEN r.roi <= 0 THEN r.trade_spend ELSE 0 END) / SUM(r.trade_spend), 3) share_at_risk,
  ROUND(SUM(r.incremental_profit), 0) net_incremental_profit,
  ROUND(SUM(CASE WHEN r.roi <= 0 THEN r.incremental_profit ELSE 0 END), 0) loss_on_losing_promos
FROM gold_promo_roi r JOIN silver_calendar c ON c.week_id = r.start_week
GROUP BY ROLLUP (c.fiscal_year) ORDER BY c.fiscal_year NULLS LAST;

-- 6. Trade spend vs. gross revenue and per unit case (D6, E-0702): the units bottlers report (NSR/uc, EBIT/uc)
WITH s AS (SELECT SUM(unit_cases) cases, SUM(unit_cases * price_per_unit_case) gross_revenue FROM gold_sales_weekly),
r AS (SELECT SUM(trade_spend) spend, SUM(CASE WHEN roi <= 0 THEN trade_spend ELSE 0 END) spend_losing, SUM(incremental_profit) net FROM gold_promo_roi)
SELECT ROUND(s.cases) unit_cases, ROUND(s.gross_revenue) gross_revenue, ROUND(r.spend / s.gross_revenue, 3) spend_pct_revenue,
  ROUND(r.spend_losing / s.gross_revenue, 3) losing_spend_pct_revenue, ROUND(r.spend / s.cases, 2) spend_per_case, ROUND(r.net / s.cases, 3) net_profit_per_case
FROM s CROSS JOIN r;

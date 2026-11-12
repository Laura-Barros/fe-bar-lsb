-- D3: the one governed ROI definition, used by the pipeline (gold_promo_roi), model evaluation, the app and Genie.
-- Run once in the SQL editor before the pipeline picks up src/lakeflow/04_roi.sql.
CREATE OR REPLACE FUNCTION serverless_stable_lsb_catalog.promo_copilot.promo_roi(
  net_incremental_cases DOUBLE, cannibalized_cases DOUBLE, total_promo_cases DOUBLE,
  discount_per_case DOUBLE, fixed_fees DOUBLE, margin_per_case DOUBLE, sister_margin_per_case DOUBLE)
RETURNS STRUCT<trade_spend DOUBLE, incremental_gp DOUBLE, incremental_profit DOUBLE, roi DOUBLE>
COMMENT 'D3 gross-profit ROI net of cannibalization; the discount is paid on all promo-week cases, incl. baseline.'
RETURN named_struct(
  'trade_spend', discount_per_case * total_promo_cases + fixed_fees,
  'incremental_gp', net_incremental_cases * margin_per_case - cannibalized_cases * sister_margin_per_case,
  'incremental_profit', net_incremental_cases * margin_per_case - cannibalized_cases * sister_margin_per_case
    - (discount_per_case * total_promo_cases + fixed_fees),
  'roi', (net_incremental_cases * margin_per_case - cannibalized_cases * sister_margin_per_case
    - (discount_per_case * total_promo_cases + fixed_fees)) / NULLIF(discount_per_case * total_promo_cases + fixed_fees, 0));

-- Example (app / Genie): SELECT promo_roi(500, 50, 2000, 0.8, 40, 4.4, 4.4).roi;

-- Silver: typed, validated tables (CSV empty strings -> NULL via NULLIF/TRY_CAST). DROP ROW = bad rows never reach gold; counts are in the event log.

CREATE OR REFRESH MATERIALIZED VIEW silver_store (
  CONSTRAINT store_key EXPECT (store_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT known_bottler EXPECT (bottler_id IN ('B_NORTH', 'B_SOUTH')) ON VIOLATION DROP ROW
) AS SELECT CAST(store_id AS STRING) store_id, CAST(bottler_id AS STRING) bottler_id,
  CAST(retailer AS STRING) retailer, CAST(cluster AS INT) cluster, CAST(open_week AS INT) open_week
FROM bronze_dim_store;

CREATE OR REFRESH MATERIALIZED VIEW silver_product (
  CONSTRAINT product_key EXPECT (product_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT positive_uc_factor EXPECT (unit_case_factor > 0) ON VIOLATION DROP ROW
) AS SELECT CAST(product_id AS STRING) product_id, CAST(brand AS STRING) brand, CAST(version AS STRING) version,
  CAST(category AS STRING) category, CAST(pack AS STRING) pack, CAST(unit_case_factor AS DOUBLE) unit_case_factor,
  CAST(launch_week AS INT) launch_week, CAST(sister_group AS STRING) sister_group
FROM bronze_dim_product;

CREATE OR REFRESH MATERIALIZED VIEW silver_calendar (
  CONSTRAINT week_key EXPECT (week_id IS NOT NULL AND week_of_year BETWEEN 1 AND 53) ON VIOLATION FAIL UPDATE
) AS SELECT CAST(week_id AS INT) week_id, CAST(week_start AS DATE) week_start, CAST(fiscal_year AS INT) fiscal_year,
  CAST(week_of_year AS INT) week_of_year, NULLIF(CAST(holiday AS STRING), '') holiday
FROM bronze_dim_calendar;

CREATE OR REFRESH MATERIALIZED VIEW silver_price_cost (
  CONSTRAINT positive_margin EXPECT (margin_per_unit_case > 0)
) AS SELECT CAST(product_id AS STRING) product_id, CAST(week_id AS INT) week_id,
  CAST(regular_unit_price AS DOUBLE) regular_unit_price, CAST(price_per_unit_case AS DOUBLE) price_per_unit_case,
  CAST(cogs_per_unit_case AS DOUBLE) cogs_per_unit_case, CAST(margin_per_unit_case AS DOUBLE) margin_per_unit_case
FROM bronze_price_cost;

CREATE OR REFRESH MATERIALIZED VIEW silver_promo_calendar (
  CONSTRAINT promo_key EXPECT (promo_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT valid_dates EXPECT (end_week >= start_week) ON VIOLATION DROP ROW,
  CONSTRAINT valid_discount EXPECT (effective_discount BETWEEN 0 AND 0.6) ON VIOLATION DROP ROW,
  CONSTRAINT known_mechanic EXPECT (mechanic IN ('tpr', 'multibuy', 'bogo', 'display_only'))
) AS SELECT CAST(promo_id AS STRING) promo_id, CAST(store_id AS STRING) store_id, CAST(product_id AS STRING) product_id,
  CAST(start_week AS INT) start_week, CAST(end_week AS INT) end_week, CAST(mechanic AS STRING) mechanic,
  CAST(qty_required AS INT) qty_required, TRY_CAST(NULLIF(offer_price, '') AS DOUBLE) offer_price,
  CAST(display AS BOOLEAN) display, CAST(feature AS BOOLEAN) feature,
  CAST(regular_unit_price AS DOUBLE) regular_unit_price, CAST(effective_discount AS DOUBLE) effective_discount,
  CAST(fixed_fees AS DOUBLE) fixed_fees
FROM bronze_promo_calendar;

CREATE OR REFRESH MATERIALIZED VIEW silver_sales_weekly (
  CONSTRAINT sales_keys EXPECT (store_id IS NOT NULL AND product_id IS NOT NULL AND week_id IS NOT NULL) ON VIOLATION DROP ROW,
  CONSTRAINT non_negative_volume EXPECT (unit_cases >= 0 AND units >= 0) ON VIOLATION DROP ROW
) AS SELECT CAST(store_id AS STRING) store_id, CAST(product_id AS STRING) product_id, CAST(week_id AS INT) week_id,
  CAST(units AS INT) units, CAST(unit_cases AS DOUBLE) unit_cases, CAST(actual_price AS DOUBLE) actual_price
FROM bronze_sales_weekly;

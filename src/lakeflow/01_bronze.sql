-- Bronze: raw synthetic CSVs from the landing Volume, ingested incrementally as strings (silver does the typing).

CREATE OR REFRESH STREAMING TABLE bronze_dim_bottler
COMMENT 'Raw dim_bottler (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/dim_bottler/', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REFRESH STREAMING TABLE bronze_dim_store
COMMENT 'Raw dim_store (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/dim_store/', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REFRESH STREAMING TABLE bronze_dim_product
COMMENT 'Raw dim_product (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/dim_product/', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REFRESH STREAMING TABLE bronze_dim_calendar
COMMENT 'Raw dim_calendar (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/dim_calendar/', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REFRESH STREAMING TABLE bronze_price_cost
COMMENT 'Raw price_cost (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/price_cost/', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REFRESH STREAMING TABLE bronze_promo_calendar
COMMENT 'Raw promo_calendar (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/promo_calendar/', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REFRESH STREAMING TABLE bronze_sales_weekly
COMMENT 'Raw sales_weekly (synthetic)'
AS SELECT *, _metadata.file_path AS source_file, current_timestamp() AS ingested_at
FROM STREAM read_files('/Volumes/serverless_stable_lsb_catalog/promo_copilot/landing/sales_weekly/', format => 'csv', header => true, inferColumnTypes => false);

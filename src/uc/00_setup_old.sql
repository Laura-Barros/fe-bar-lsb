-- Run once in the SQL editor BEFORE the first pipeline run.
-- Bottler access mapping + row filter used by the gold tables (D3/D4: bottler separation).
USE CATALOG serverless_stable_lsb_catalog;
USE SCHEMA promo_copilot;

CREATE TABLE IF NOT EXISTS bottler_access (principal STRING, bottler_id STRING)
COMMENT 'Synthetic demo mapping: which principal sees which bottler (* = all).';

-- Pipeline owner must map to * so pipeline refreshes see every bottler.
INSERT INTO bottler_access
SELECT current_user(), '*'
WHERE NOT EXISTS (SELECT 1 FROM bottler_access WHERE principal = current_user());

CREATE OR REPLACE FUNCTION bottler_filter(b STRING)
RETURNS BOOLEAN
COMMENT 'Row filter: caller sees only bottlers mapped to them in bottler_access.'
RETURN EXISTS (
  SELECT 1 FROM serverless_stable_lsb_catalog.promo_copilot.bottler_access a
  WHERE a.principal = current_user() AND (a.bottler_id = '*' OR a.bottler_id = b));

-- Phase 04: Lakebase scenario tables (D4). Run in the Lakebase SQL editor.
-- Do NOT commit the connection string to the repo.
CREATE SCHEMA IF NOT EXISTS promo_copilot;
SET search_path TO promo_copilot;

CREATE TABLE IF NOT EXISTS promo_scenario (
  scenario_id   TEXT PRIMARY KEY DEFAULT gen_random_uuid()::TEXT,
  bottler_id    TEXT NOT NULL,
  analyst       TEXT NOT NULL DEFAULT current_user,
  retailer      TEXT,
  name          TEXT,
  status        TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','submitted','approved','rejected')),
  version       INT NOT NULL DEFAULT 1,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS promo_scenario_line (
  line_id             TEXT PRIMARY KEY DEFAULT gen_random_uuid()::TEXT,
  scenario_id         TEXT NOT NULL REFERENCES promo_scenario(scenario_id),
  product_id          TEXT NOT NULL,
  store_cluster       INT,
  start_week          INT NOT NULL,
  end_week            INT NOT NULL,
  mechanic            TEXT,
  effective_discount  DOUBLE PRECISION,
  display             BOOLEAN DEFAULT FALSE,
  feature             BOOLEAN DEFAULT FALSE,
  fixed_fees          DOUBLE PRECISION DEFAULT 0,
  predicted_lift_ratio  DOUBLE PRECISION,
  predicted_cases       DOUBLE PRECISION,
  roi                   DOUBLE PRECISION,
  incremental_profit    DOUBLE PRECISION,
  breakeven_lift        DOUBLE PRECISION,
  top_drivers           JSONB,
  model_name            TEXT,
  model_version         TEXT,
  scored_at             TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS scenario_status_history (
  id            TEXT PRIMARY KEY DEFAULT gen_random_uuid()::TEXT,
  scenario_id   TEXT NOT NULL REFERENCES promo_scenario(scenario_id),
  old_status    TEXT,
  new_status    TEXT NOT NULL,
  changed_by    TEXT NOT NULL DEFAULT current_user,
  changed_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE promo_scenario ENABLE ROW LEVEL SECURITY;
ALTER TABLE promo_scenario FORCE ROW LEVEL SECURITY;  -- owner too; roles with BYPASSRLS still skip it (E-0402)
DO $$ BEGIN
  CREATE POLICY bottler_isolation ON promo_scenario
    USING (bottler_id = current_setting('app.bottler_id', true)
           OR current_setting('app.bottler_id', true) = '*');
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

CREATE INDEX IF NOT EXISTS idx_scenario_bottler ON promo_scenario (bottler_id, status);
CREATE INDEX IF NOT EXISTS idx_line_scenario ON promo_scenario_line (scenario_id);

-- Smoke test: insert a draft scenario and check it's there
INSERT INTO promo_scenario (bottler_id, retailer, name)
  VALUES ('B_NORTH', 'grocery', 'July 4th 12-pack test') ON CONFLICT DO NOTHING;
SELECT scenario_id, bottler_id, status, version, created_at FROM promo_scenario;

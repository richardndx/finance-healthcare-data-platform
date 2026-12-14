CREATE SCHEMA IF NOT EXISTS work;
CREATE SCHEMA IF NOT EXISTS published;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE TABLE IF NOT EXISTS audit.release_log(
  release_id text PRIMARY KEY, project text NOT NULL,
  published_at timestamptz NOT NULL DEFAULT now(), row_count bigint NOT NULL);
CREATE TABLE IF NOT EXISTS work.target(
 fiscal_year int NOT NULL, quarter int NOT NULL CHECK(quarter BETWEEN 1 AND 4),
 period_start date NOT NULL, period_end date NOT NULL, definition text NOT NULL,
 sales_usd numeric NOT NULL CHECK(sales_usd>0), cost_usd numeric NOT NULL CHECK(cost_usd>=0),
 operating_usd numeric NOT NULL, gross_profit_effect_usd numeric NOT NULL, cutoff date NOT NULL,
 PRIMARY KEY(fiscal_year,quarter));

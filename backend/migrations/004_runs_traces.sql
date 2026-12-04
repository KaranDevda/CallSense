CREATE TABLE IF NOT EXISTS runs (
  run_id text PRIMARY KEY,
  call_id text NOT NULL,
  customer_id text,
  status text NOT NULL CHECK (status IN ('running','awaiting_approval','completed','failed')),
  error text,
  result jsonb,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS traces (
  id bigserial PRIMARY KEY,
  run_id text NOT NULL,
  node text NOT NULL,
  status text NOT NULL CHECK (status IN ('running','ok','error')),
  prompt_version text,
  model text,
  tokens_in integer NOT NULL DEFAULT 0,
  tokens_out integer NOT NULL DEFAULT 0,
  cost_inr numeric NOT NULL DEFAULT 0,
  llm_calls integer NOT NULL DEFAULT 0,
  started_at timestamptz NOT NULL DEFAULT now(),
  finished_at timestamptz,
  latency_ms integer,
  detail jsonb
);
CREATE INDEX IF NOT EXISTS traces_run ON traces (run_id, id);

CREATE TABLE IF NOT EXISTS calls (
  call_id text PRIMARY KEY,
  language text,
  transcript jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

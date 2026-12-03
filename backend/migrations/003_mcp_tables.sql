ALTER TABLE calls ADD COLUMN IF NOT EXISTS customer_id text;
ALTER TABLE calls ADD COLUMN IF NOT EXISTS summary text;

CREATE TABLE IF NOT EXISTS approvals (
  approval_id bigserial PRIMARY KEY,
  run_id text,
  tool text NOT NULL,
  status text NOT NULL CHECK (status IN ('pending','approved','rejected')),
  decided_by text,
  created_at timestamptz NOT NULL DEFAULT now(),
  decided_at timestamptz
);
CREATE TABLE IF NOT EXISTS tasks (
  task_id bigserial PRIMARY KEY,
  customer_id text NOT NULL REFERENCES customers(customer_id),
  title text NOT NULL,
  due_at timestamptz,
  priority text NOT NULL,
  evidence text NOT NULL,
  status text NOT NULL DEFAULT 'open',
  approval_id bigint NOT NULL REFERENCES approvals(approval_id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS callbacks (
  callback_id bigserial PRIMARY KEY,
  customer_id text NOT NULL REFERENCES customers(customer_id),
  scheduled_for timestamptz NOT NULL,
  reason text NOT NULL,
  evidence text NOT NULL,
  approval_id bigint NOT NULL REFERENCES approvals(approval_id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS email_drafts (
  draft_id bigserial PRIMARY KEY,
  customer_id text NOT NULL REFERENCES customers(customer_id),
  subject text NOT NULL,
  body text NOT NULL,
  evidence text NOT NULL,
  approval_id bigint NOT NULL REFERENCES approvals(approval_id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS review_flags (
  flag_id bigserial PRIMARY KEY,
  call_id text NOT NULL REFERENCES calls(call_id),
  rule_id text NOT NULL,
  severity text NOT NULL,
  evidence text NOT NULL,
  approval_id bigint NOT NULL REFERENCES approvals(approval_id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS tool_calls (
  id bigserial PRIMARY KEY,
  tool text NOT NULL,
  kind text NOT NULL CHECK (kind IN ('read','write')),
  args jsonb NOT NULL,
  approval_id bigint,
  idempotency_key text,
  status text NOT NULL CHECK (status IN ('ok','error')),
  result jsonb,
  error_code text,
  created_at timestamptz NOT NULL DEFAULT now()
);
-- one successful result per (tool, idempotency key): the DB enforces idempotency
CREATE UNIQUE INDEX IF NOT EXISTS tool_calls_idem
  ON tool_calls (tool, idempotency_key) WHERE status = 'ok' AND idempotency_key IS NOT NULL;

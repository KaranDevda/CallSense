# Deploying the public demo

Nothing here has been run for you: it needs your own accounts and your own API key. Free tiers change, so
check each provider's current limits before you start.

## 0. Before anything public
1. Set a **monthly spend limit** in the Anthropic console.
2. Public mode is a flag, not a code change: `PUBLIC_DEMO=true` disables uploads and restricts runs to the
   bundled sample calls. `DAILY_RUN_CAP` (default 200) and `RUN_RATE_PER_MIN` (default 10, per IP, in memory)
   limit cost. The in-memory limiter is per process: run one API instance.
3. Only synthetic transcripts are in the repo. Keep it that way.

## 1. Database (Neon or Supabase)
Create a Postgres 16 database and copy its connection string (include `sslmode=require`). The API container
runs migrations and loads the fake CRM on every start (both idempotent).

## 2. API (Railway or Render)
Build from the repo root with `backend/Dockerfile`. Environment variables:
`DATABASE_URL`, `ANTHROPIC_API_KEY`, `PUBLIC_DEMO=true`, `CORS_ORIGINS=https://<your-vercel-domain>`,
optionally `DAILY_RUN_CAP`, `RUN_RATE_PER_MIN`. Health check path: `/health`.

## 3. Frontend (Vercel)
Project root `frontend/`. Environment variable `NEXT_PUBLIC_API_URL=https://<your-api-domain>`.
(The dashboard calls the API from the browser, so the API must allow that origin via `CORS_ORIGINS`.)

## 4. Smoke test
Open the site → banner "Demo with synthetic data" → run `sample_01` → approve → check the Trace page.
`GET <api>/health` should show `"public_demo": true`.

## 5. Local full stack (needs Docker)
`ANTHROPIC_API_KEY=... docker compose -f docker-compose.full.yml up --build` → http://localhost:3000.

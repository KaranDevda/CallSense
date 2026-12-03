# CallSense – rules for Claude

Project: multi-agent post-call intelligence. Transcripts in, summary +
entities + compliance flags + human-approved CRM actions out.
Full plan: docs/SOP.md.

## Who I am
Full-stack dev (TypeScript, Node, PostgreSQL, Next.js) learning AI
engineering; newer to Python. I must explain every line in interviews.

## Rules
- Work ONE phase at a time from docs/SOP.md. Do not build ahead.
- Before coding, give me a short plan and wait for my OK.
- Use only synthetic data. Never add real customer data or anything
  from my employer.
- All model calls go through app/llm.py (retries, Pydantic validation,
  caching, token and cost logging). No direct SDK calls elsewhere.
- Every agent output and tool argument is a Pydantic model.
- Write tools may only run after a recorded human approval. Never add
  a code path that skips approval.
- Never invent metrics. Numbers come only from eval/results/.
- Secrets only in .env via config.py.
- Every module gets pytest tests; run them before saying "done".
- Keep it light: no local models, no extra heavy Docker services.
  Kill child processes on exit; never leave orphan Python workers.
- After each phase: explain what you built, how I verify it, then
  quiz me on the "Understand before moving on" questions.
- Record design decisions in docs/decisions.md.

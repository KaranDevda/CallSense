# Design decisions

1. **psycopg v3, plain SQL, no ORM** – I must explain every line; SQL is familiar from Postgres/Node work.
2. **Single LLM wrapper (app/llm.py)** – retries, validation, caching, cost logging in one place; tests fake one client.
3. **Plain SQL migrations + tiny runner** – no framework to learn; migrations are ordered files tracked in a table.
4. **Specs are built by code from a seed, labels first** – 300 YAML specs hold the ground truth (entities, rules broken, expected actions) before any transcript exists; exact 30% violation / 15% tricky mix is enforced, not left to chance.
5. **Draft gold is `verified: false` until a human confirms** – `split` refuses unverified labels, so test numbers can't rest on unread data.
6. **Alignment checker never sees the spec** – Haiku reads the transcript cold; code compares to the spec, so disagreements are real signals (and generator≠checker model reduces self-agreement bias).
7. **Test split frozen by hash** – `split.json` is write-once; `split check` recomputes a SHA-256 over test gold.
8. **Seed CRM generated from the specs** – guarantees orders/customers/open tickets match the transcripts (~20% of calls have an existing open ticket for the duplicate-action guardrail).

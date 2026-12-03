# Design decisions

1. **psycopg v3, plain SQL, no ORM** – I must explain every line; SQL is familiar from Postgres/Node work.
2. **Single LLM wrapper (app/llm.py)** – retries, validation, caching, cost logging in one place; tests fake one client.
3. **Plain SQL migrations + tiny runner** – no framework to learn; migrations are ordered files tracked in a table.

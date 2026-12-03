# Design decisions

1. **psycopg v3, plain SQL, no ORM** – I must explain every line; SQL is familiar from Postgres/Node work.
2. **Single LLM wrapper (app/llm.py)** – retries, validation, caching, cost logging in one place; tests fake one client.
3. **Plain SQL migrations + tiny runner** – no framework to learn; migrations are ordered files tracked in a table.
4. **Specs are built by code from a seed, labels first** – 300 YAML specs hold the ground truth (entities, rules broken, expected actions) before any transcript exists; exact 30% violation / 15% tricky mix is enforced, not left to chance.
5. **Draft gold is `verified: false` until a human confirms** – `split` refuses unverified labels, so test numbers can't rest on unread data.
6. **Alignment checker never sees the spec** – Haiku reads the transcript cold; code compares to the spec, so disagreements are real signals (and generator≠checker model reduces self-agreement bias).
7. **Test split frozen by hash** – `split.json` is write-once; `split check` recomputes a SHA-256 over test gold.
8. **Seed CRM generated from the specs** – guarantees orders/customers/open tickets match the transcripts (~20% of calls have an existing open ticket for the duplicate-action guardrail).
9. **mcp pinned `<2`** – the SOP's FastMCP API (`mcp.server.fastmcp`) was renamed to `MCPServer` in mcp 2.x; pinning keeps the documented API.
10. **Approval + idempotency live in one helper (`mcp_server/core.py`)** – every write tool goes through `run_write`: approval must exist, be `approved`, and be granted for THAT tool; then a replay check; then the write and its log row commit in one transaction. Defence in depth: a buggy agent still can't write.
11. **Idempotency stored in `tool_calls` with a partial unique index** (tool, key) WHERE status='ok' – the database, not app code, guarantees one result per key; a race returns the winner's result.
12. **Structured errors, not exceptions** – tools return `{ok:false, error:{code,message,hint}}` so the agent can react; failures are logged too.
13. **Tests run against a real Postgres (`callsense_test`)** – approval/idempotency/transaction behaviour is the point, so mocks would prove nothing; tests skip if the DB is absent.
14. **One canonical "prepared" transcript** (PII-masked, `<`/`>` stripped) is what every agent sees and what every evidence check uses – so quotes containing `[OTP]` verify, and a caller cannot close our `<transcript>` tag.
15. **OTP masking is context-based** – digits are masked in a turn that mentions OTP/PIN/CVV and in the next turn (the customer's reply rarely repeats the word); order IDs and amounts are left alone. Limitation: an OTP read out with no nearby trigger word would slip through.
16. **Evidence verifier checks the CITED turn** (not "anywhere") after whitespace/case normalising; unverified flags/promises are dropped and returned in `AgentRun.dropped`. It can still miss: a real quote attached to the wrong rule, a misread of context, or a violation the model never flagged.
17. **Severity is overwritten from the rulebook in code** – the model only decides *whether* a rule was broken, not how serious it is.
18. **Ablation switches built into the compliance agent** (`include_examples`, `verify_evidence`, `model`) so Phase 6 E3/E4/E5 are config flips, not new code.
19. **Absence rules (R4/R6/R8) cite the triggering turn** – a missing action has no quote of its own, so evidence = the turn where the duty arose (documented in the prompt and label guide).

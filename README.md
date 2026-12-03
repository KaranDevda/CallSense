# CallSense

Multi-agent post-call intelligence: transcript in → summary, entities, compliance flags and human-approved CRM actions out.
Synthetic data only. Status: Phase 0 (setup).

## Run
```
cp .env.example .env   # add ANTHROPIC_API_KEY
make db && make dev    # Postgres + API on :8000 (/health, /docs)
make test && make lint
```

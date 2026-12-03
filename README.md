# CallSense

Multi-agent post-call intelligence: transcript in → summary, entities, compliance flags and human-approved CRM actions out.
Synthetic data only. Status: Phases 0-3 built; UI is a scripted demo until Phases 4-7.

## Run
```
cp .env.example .env   # add ANTHROPIC_API_KEY
make db && make dev    # Postgres + API on :8000 (/health, /docs)
make test && make lint
```

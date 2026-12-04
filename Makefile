.PHONY: db dev test lint migrate
db:
	docker compose up -d --wait db
migrate:
	cd backend && uv run python -m app.migrate
dev: migrate
	cd backend && uv run uvicorn app.main:app --reload --port 8000
test:
	cd backend && uv run pytest -q
lint:
	cd backend && uv run ruff check . && uv run ruff format --check .

# Phase 1 (data)
specs:
	cd backend && uv run python -m app.datagen.specs --n 300
preview:        # generate 5 transcripts first (needs ANTHROPIC_API_KEY)
	cd backend && uv run python -m app.datagen.generate --limit 5
data:           # generate all 300 (costs money)
	cd backend && uv run python -m app.datagen.generate --all
align:
	cd backend && uv run python -m app.datagen.align
seed:
	cd backend && uv run python -m app.datagen.seed_crm --load
review-queue:
	cd backend && uv run python -m app.datagen.review queue
review-show:
	cd backend && uv run python -m app.datagen.review show $(CALL)
review-confirm:
	cd backend && uv run python -m app.datagen.review confirm $(CALL)
split:
	cd backend && uv run python -m app.datagen.split candidates && uv run python -m app.datagen.split split
report:
	cd backend && uv run python -m app.datagen.report

# Phase 2 (MCP)
mcp:            # stdio server
	cd backend && uv run python -m mcp_server.server
mcp-http:
	cd backend && uv run python -m mcp_server.server --transport http
inspect:        # MCP Inspector UI in the browser
	cd backend && npx @modelcontextprotocol/inspector uv run python -m mcp_server.server

# Phase 3 (agents)
agent:          # make agent A=compliance CALL=call_017
	cd backend && uv run python -m app.agents.cli $(A) $(CALL)
injection:      # live check (needs API key): injected text must not change compliance output
	cd backend && uv run python -m app.agents.cli injection

# Phases 4-5 (graph)
run:            # make run CALL=call_017
	cd backend && uv run python -m app.graph.cli run $(CALL)
pending:
	cd backend && uv run python -m app.graph.cli pending
approve:        # make approve RUN=<id> ACTION=0|all  (add REJECT=1 to reject)
	cd backend && uv run python -m app.graph.cli approve $(RUN) $(ACTION) $(if $(REJECT),--reject,)

# UI
web:
	cd frontend && npm run dev

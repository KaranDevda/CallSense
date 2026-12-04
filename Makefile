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
	cd backend && uv run ruff check . ../eval && uv run ruff format --check . ../eval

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

# Phase 6 (evaluation). Dev split by default; test split needs FINAL=1. All need CONFIG=e2_multi_agent_haiku_mix
eval:           # make eval CONFIG=e0_single_prompt   (add FINAL=1 for the frozen test set; costs API money)
	cd backend && uv run python ../eval/run_eval.py ../eval/configs/$(CONFIG).yaml --yes $(if $(FINAL),--split test --final,)
compare:        # make compare RUNS="e0_single_prompt_test e2_multi_agent_haiku_mix_test"
	cd backend && uv run python ../eval/compare_runs.py --by-language $(RUNS)
judge-sheet:    # make judge-sheet RUN=e2_multi_agent_haiku_mix_test  -> grade 30 summaries by hand
	cd backend && uv run python ../eval/judge.py sheet $(RUN)
judge-agree:
	cd backend && uv run python ../eval/judge.py agree $(RUN)

# UI
web:
	cd frontend && npm run dev

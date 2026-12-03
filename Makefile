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

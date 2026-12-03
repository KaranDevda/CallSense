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

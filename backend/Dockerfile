# API image. Build from the REPO ROOT:  docker build -f backend/Dockerfile -t callsense-api .
# Layout inside the image mirrors the repo (/app/backend, /app/data, /app/docs, /app/eval) because the
# code finds the rulebook, transcripts and eval results by relative path.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
COPY data/ /app/data/
COPY docs/ /app/docs/
COPY eval/ /app/eval/
RUN useradd --create-home --uid 1000 app && chown -R app /app
USER app
ENV PATH="/app/backend/.venv/bin:$PATH" PORT=8000
EXPOSE 8000
# migrate + load the fake CRM (idempotent), then serve. One uvicorn process: no extra workers to orphan.
CMD ["sh", "-c", "python -m app.migrate && python -m app.datagen.seed_crm --load && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]

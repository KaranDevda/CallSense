import os

import psycopg
import pytest

from app.config import settings

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://callsense:callsense@localhost:5432/callsense_test"
)


@pytest.fixture(scope="session")
def db_ready():
    try:
        psycopg.connect(TEST_URL, connect_timeout=2).close()
    except psycopg.OperationalError:
        pytest.skip("test Postgres not available (create database callsense_test)")
    old = settings.database_url
    settings.database_url = TEST_URL  # every app.db.connect() now hits the test DB
    from app.migrate import run

    run()
    yield
    settings.database_url = old


@pytest.fixture
def db(db_ready):
    from app.db import connect

    with connect() as conn:
        conn.execute(
            "TRUNCATE runs, traces, approvals, tasks, callbacks, email_drafts, review_flags, tool_calls, tickets, "
            "orders, customers, calls RESTART IDENTITY CASCADE"
        )
        conn.execute("INSERT INTO customers VALUES ('C1','Test User','XXXXXX1234')")
        conn.execute("INSERT INTO orders VALUES ('45821','C1','earbuds',1299,'refund_pending')")
        conn.execute("INSERT INTO tickets VALUES ('T-1','C1','45821','open','refund')")
        conn.execute(
            "INSERT INTO calls (call_id, language, transcript, customer_id, summary) "
            "VALUES ('call_1','hinglish','{}','C1','Refund query')"
        )
    return connect


@pytest.fixture(autouse=True)
def _pin_models(monkeypatch):
    """Tests must not depend on the developer's .env (e.g. Gemini model names have no price entry)."""
    monkeypatch.setattr(settings, "model_sonnet", "claude-sonnet-5-5")
    monkeypatch.setattr(settings, "model_haiku", "claude-haiku-5-5")
    monkeypatch.setattr(settings, "llm_provider", "anthropic")

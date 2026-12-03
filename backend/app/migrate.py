"""Tiny migration runner: applies migrations/*.sql in name order, once each."""

from pathlib import Path

from app.db import connect

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


def run(directory: Path = MIGRATIONS) -> list[str]:
    applied_now = []
    with connect() as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations "
            "(name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations")}
        for f in sorted(directory.glob("*.sql")):
            if f.name in done:
                continue
            conn.execute(f.read_text())
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
            applied_now.append(f.name)
    return applied_now


if __name__ == "__main__":
    print("applied:", run() or "nothing new")

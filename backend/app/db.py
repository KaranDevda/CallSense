import psycopg

from app.config import settings


def connect() -> psycopg.Connection:
    return psycopg.connect(settings.database_url)


def check_db() -> bool:
    with connect() as conn:
        return conn.execute("SELECT 1").fetchone() == (1,)

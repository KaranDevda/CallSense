import psycopg
from fastapi import FastAPI, HTTPException

from app.db import check_db

app = FastAPI(title="CallSense")


@app.get("/health")
def health() -> dict:
    try:
        check_db()
    except psycopg.Error as e:
        raise HTTPException(
            status_code=503, detail=f"database unavailable: {type(e).__name__}"
        ) from e
    return {"status": "ok", "database": "ok"}

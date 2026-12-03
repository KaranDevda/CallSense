import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.db import check_db

app = FastAPI(title="CallSense")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    try:
        check_db()
    except psycopg.Error as e:
        raise HTTPException(
            status_code=503, detail=f"database unavailable: {type(e).__name__}"
        ) from e
    return {"status": "ok", "database": "ok"}

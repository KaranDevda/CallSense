from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api import router
from app.config import settings
from app.db import check_db, connect


@asynccontextmanager
async def lifespan(_: FastAPI):
    """A run still marked 'running' when the server starts was killed mid-way: mark it failed
    (paused runs are safe - they live in the Postgres checkpointer)."""
    try:
        with connect() as conn:
            conn.execute(
                "UPDATE runs SET status='failed', error='server restarted while running', updated_at=now() "
                "WHERE status='running'"
            )
    except psycopg.Error:
        pass  # DB down at boot: /health will say so
    yield


app = FastAPI(title="CallSense", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
app.include_router(router)


@app.get("/health")
def health() -> dict:
    try:
        check_db()
    except psycopg.Error as e:
        raise HTTPException(
            status_code=503, detail=f"database unavailable: {type(e).__name__}"
        ) from e
    return {"status": "ok", "database": "ok", "public_demo": settings.public_demo}

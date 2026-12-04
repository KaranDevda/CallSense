"""Load a call (calls table, else data files), mask PII, resolve its customer."""

import yaml
from psycopg.types.json import Jsonb

from app.agents.base import prepare_transcript
from app.agents.cli import INJECTION_DIR
from app.datagen.util import SCENARIOS, SYNTHETIC, read_json
from app.db import connect
from app.schemas.transcript import Transcript


def load_raw(call_id: str) -> Transcript:
    with connect() as conn:
        row = conn.execute("SELECT transcript FROM calls WHERE call_id=%s", (call_id,)).fetchone()
    if row and row[0].get("turns"):
        return Transcript.model_validate(row[0])
    for d in (SYNTHETIC, INJECTION_DIR):
        p = d / f"{call_id}.json"
        if p.exists():
            return Transcript.model_validate(read_json(p))
    raise LookupError(f"no transcript for call {call_id}")


def customer_for(call_id: str) -> str | None:
    with connect() as conn:
        row = conn.execute("SELECT customer_id FROM calls WHERE call_id=%s", (call_id,)).fetchone()
    if row and row[0]:
        return row[0]
    spec = SCENARIOS / f"{call_id}.yaml"
    if spec.exists():
        return yaml.safe_load(spec.read_text())["customer"]["customer_id"]
    return None


def store_call(raw: Transcript, customer_id: str | None) -> None:
    """Upsert the call row (raw transcript stays in the DB only; agents and checkpoints get the masked copy)."""
    with connect() as conn:
        conn.execute(
            "INSERT INTO calls (call_id, language, transcript, customer_id) VALUES (%s,%s,%s,%s) "
            "ON CONFLICT (call_id) DO UPDATE SET transcript=EXCLUDED.transcript, "
            "language=EXCLUDED.language, customer_id=COALESCE(EXCLUDED.customer_id, calls.customer_id)",
            (raw.call_id, raw.language, Jsonb(raw.model_dump(mode="json")), customer_id),
        )


def ingest(call_id: str, customer_id: str | None) -> tuple[Transcript, str | None]:
    raw = load_raw(call_id)
    cust = customer_id or customer_for(call_id)
    store_call(raw, cust)
    return prepare_transcript(raw), cust

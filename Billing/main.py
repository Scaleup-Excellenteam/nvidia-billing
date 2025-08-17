from __future__ import annotations
import sqlite3, os
from datetime import datetime, timezone
from typing import Optional, Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MONEY_DECIMALS = 6

DB_PATH = os.getenv("DB_PATH", "billing.db")

app = FastAPI(title="Team-4 Billing MOC (SQLite)", version="0.3.0")

# ---------- DB helpers ----------
def utcnow() -> datetime:
    return datetime.now(timezone.utc)

def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()

def parse_iso(s: str) -> datetime:
    # accepts 'Z' suffix; raises on bad input
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)

def ensure_dt(x):
    """Normalize DB timestamp (str/None/datetime) to aware UTC datetime (or None)."""
    if x is None:
        return None
    if isinstance(x, datetime):
        # make aware UTC if naive
        return x.replace(tzinfo=timezone.utc) if x.tzinfo is None else x.astimezone(timezone.utc)
    # assume ISO string like "2025-08-17T18:43:10.433855" or "...Z"
    s = str(x).replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        # last resort: drop fractional seconds
        dt = datetime.fromisoformat(s.split(".")[0])
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)

def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
    conn.row_factory = sqlite3.Row
    return conn

def init_db() -> None:
    with db() as conn:
        c = conn.cursor()
        c.execute("""
        CREATE TABLE IF NOT EXISTS containers (
            container_id TEXT PRIMARY KEY,
            customer_id  TEXT NOT NULL,
            image        TEXT NOT NULL,
            start_time   TIMESTAMP NOT NULL,
            end_time     TIMESTAMP
        );
        """)
        c.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            ts   TIMESTAMP NOT NULL,
            container_id TEXT NOT NULL,
            info TEXT
        );
        """)
        c.execute("""
        CREATE TABLE IF NOT EXISTS violations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts TIMESTAMP NOT NULL,
            container_id TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL NOT NULL,
            lim REAL NOT NULL,
            extra_charge REAL NOT NULL DEFAULT 0
        );
        """)
        conn.commit()

@app.on_event("startup")
def _startup():
    init_db()

# ---------- Schemas ----------
class Limits(BaseModel):
    vcpu: Optional[float] = None
    mem_gb: Optional[float] = None
    net_gbps: Optional[float] = None

class ContainerStarted(BaseModel):
    container_id: str
    customer_id: str
    image: str
    ts: Optional[datetime] = None
    limits: Optional[Limits] = None

class ContainerDestroyed(BaseModel):
    container_id: str
    ts: Optional[datetime] = None
    reason: Optional[str] = None

class ResourceViolation(BaseModel):
    container_id: str
    metric: Literal["vcpu","mem_gb","net_gbps"]
    value: float
    limit: float
    ts: Optional[datetime] = None

# for billing rates, in USD per hour
RATES = {
    "base.container_hour": 0.01
}

# ---------- Health ----------
@app.get("/health")
def health():
    with db() as conn:
        containers = conn.execute("SELECT COUNT(*) AS n FROM containers WHERE end_time IS NULL").fetchone()["n"]
        events = conn.execute("SELECT COUNT(*) AS n FROM events").fetchone()["n"]
        violations = conn.execute("SELECT COUNT(*) AS n FROM violations").fetchone()["n"]
    return {"ok": True, "containers": containers, "events": events, "violations": violations}

# ---------- 1) container started ----------
@app.post("/event/container_started")
def container_started(payload: ContainerStarted):
    ts = payload.ts or utcnow()
    with db() as conn:
        # simple upsert: reset end_time on restart
        conn.execute("""
            INSERT INTO containers(container_id, customer_id, image, start_time, end_time)
            VALUES (?,?,?,?,NULL)
            ON CONFLICT(container_id) DO UPDATE SET
                customer_id=excluded.customer_id,
                image=excluded.image,
                start_time=excluded.start_time,
                end_time=NULL
        """, (payload.container_id, payload.customer_id, payload.image, ts))
        conn.execute("""
            INSERT INTO events(type, ts, container_id, info)
            VALUES ('container_started', ?, ?, ?)
        """, (ts, payload.container_id, (payload.limits.model_dump_json() if payload.limits else None)))
        conn.commit()
    return {"status": "started", "container_id": payload.container_id, "ts": iso(ts)}

# ---------- 2) container destroyed ----------
@app.post("/event/container_destroyed")
def container_destroyed(payload: ContainerDestroyed):
    ts = payload.ts or utcnow()
    with db() as conn:
        cur = conn.execute("SELECT * FROM containers WHERE container_id=?", (payload.container_id,))
        row = cur.fetchone()
        if not row:
            raise HTTPException(404, f"container {payload.container_id} not found")
        if row["end_time"] is None:
            conn.execute("UPDATE containers SET end_time=? WHERE container_id=?", (ts, payload.container_id))
        conn.execute("INSERT INTO events(type, ts, container_id, info) VALUES ('container_destroyed', ?, ?, ?)",
                     (ts, payload.container_id, payload.reason))
        conn.commit()
    return {"status": "destroyed", "container_id": payload.container_id, "ts": iso(ts)}

# ---------- 3) resource limit violation ----------
@app.post("/event/resource_violation")
def resource_violation(payload: ResourceViolation):
    ts = payload.ts or utcnow()
    with db() as conn:
        conn.execute("""
            INSERT INTO violations(ts, container_id, metric, value, lim, extra_charge)
            VALUES (?,?,?,?,?,0)
        """, (ts, payload.container_id, payload.metric, payload.value, payload.limit))
        conn.execute("""
            INSERT INTO events(type, ts, container_id, info)
            VALUES ('resource_violation', ?, ?, ?)
        """, (ts, payload.container_id, f"{payload.metric}:{payload.value}>{payload.limit}"))
        conn.commit()
    return {"status": "recorded", "container_id": payload.container_id, "metric": payload.metric, "ts": iso(ts)}

# ---------- 4) invoice by customer_id ----------
@app.get("/billing/invoice/{customer_id}")
def invoice(customer_id: str, date_from: str, date_to: str):
    start = parse_iso(date_from)
    end   = parse_iso(date_to)
    if end <= start:
        raise HTTPException(400, "date_to must be after date_from")

    with db() as conn:
        cur = conn.execute("""
            SELECT container_id, image, start_time, end_time
            FROM containers
            WHERE customer_id=?
        """, (customer_id,))
        lines = []
        total_hours = 0.0
        now = utcnow()

        for r in cur.fetchall():
            c_start = ensure_dt(r["start_time"])
            c_end   = ensure_dt(r["end_time"]) or now  # bill running containers too
            # skip if we somehow lack start time
            if c_start is None:
                continue

            # compute overlap with the window safely
            s = max(c_start, start)
            e = min(c_end, end)
            if e > s:
                hours = (e - s).total_seconds() / 3600.0
                total_hours += hours
                lines.append({
                    "container_id": r["container_id"],
                    "image": r["image"],
                    "hours_in_window": round(hours, 4),
                    "cost_usd": round(hours * RATES["base.container_hour"], 4)
                })

        # violation charge (always float)
        vio_row = conn.execute("""
            SELECT COALESCE(SUM(extra_charge),0) AS x
            FROM violations
            WHERE container_id IN (SELECT container_id FROM containers WHERE customer_id=?)
              AND ts >= ? AND ts < ?
        """, (customer_id, start, end)).fetchone()
        vio_charge = float(vio_row["x"] if vio_row and vio_row["x"] is not None else 0.0)

        total_cost = round(total_hours * RATES["base.container_hour"] + vio_charge, 4)

    return {
        "customer_id": customer_id,
        "period": {"from": iso(start), "to": iso(end)},
        "rate": {"base.container_hour": RATES["base.container_hour"]},
        "summary": {
            "containers": len(lines),
            "total_hours": round(total_hours, 4),
            "violations_charge_usd": round(vio_charge, 4),
            "total_cost_usd": total_cost
        },
        "lines": lines
    }

# ---------- 5) DB fetch/debug ----------
@app.get("/db/fetch")
def db_fetch(table: Literal["containers","events","violations"]):
    with db() as conn:
        rows = conn.execute(f"SELECT * FROM {table} ORDER BY rowid DESC").fetchall()
        return {"rows": [dict(r) for r in rows]}

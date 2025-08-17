from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Literal
from datetime import datetime, timezone

app = FastAPI(title="Team-4 Billing Mock - Scenarios")

# ===== In-memory "DB" =====
CONTAINERS: Dict[str, dict] = {}      # container_id -> {image, customer_id, started_at, limits, destroyed_at?}
EVENTS: List[dict] = []               # chronological event log
VIOLATIONS: List[dict] = []           # resource limit violations
USAGE_RATES = {                       # very simple mock "rate card"
    "base.container_hour": 0.01,      # $
}
# helper
def now_utc() -> datetime:
    return datetime.now(timezone.utc)

# ===== Schemas =====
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

class InvoiceQuery(BaseModel):
    customer_id: str
    date_from: datetime
    date_to: datetime

# ===== Health =====
@app.get("/health")
def health():
    return {"ok": True, "containers": len(CONTAINERS), "events": len(EVENTS), "violations": len(VIOLATIONS)}

# ===== Scenario 1: container started =====
@app.post("/event/container_started")
def event_container_started(payload: ContainerStarted):
    ts = payload.ts or now_utc()
    CONTAINERS[payload.container_id] = {
        "container_id": payload.container_id,
        "customer_id": payload.customer_id,
        "image": payload.image,
        "limits": (payload.limits.dict() if payload.limits else {}),
        "started_at": ts,
        "destroyed_at": None
    }
    EVENTS.append({"type":"container_started","ts": ts.isoformat(), **CONTAINERS[payload.container_id]})
    return {"status":"started","container_id":payload.container_id}

# ===== Scenario 2: container destroyed =====
@app.post("/event/container_destroyed")
def event_container_destroyed(payload: ContainerDestroyed):
    ts = payload.ts or now_utc()
    rec = CONTAINERS.get(payload.container_id)
    if not rec:
        raise HTTPException(404, f"container {payload.container_id} not found")
    rec["destroyed_at"] = ts
    EVENTS.append({"type":"container_destroyed","ts": ts.isoformat(),"container_id":payload.container_id,"reason":payload.reason})
    return {"status":"destroyed","container_id":payload.container_id}

# ===== Scenario 3: resource limit violation =====
@app.post("/event/resource_violation")
def event_resource_violation(payload: ResourceViolation):
    ts = payload.ts or now_utc()
    if payload.container_id not in CONTAINERS:
        raise HTTPException(404, f"container {payload.container_id} not found")
    item = {
        "type":"resource_violation",
        "ts": ts.isoformat(),
        "container_id": payload.container_id,
        "metric": payload.metric,
        "value": payload.value,
        "limit": payload.limit
    }
    VIOLATIONS.append(item)
    EVENTS.append(item)
    return {"status":"recorded","violation": item}

# ===== Scenario 4: invoice by customer_id (simple mock) =====
@app.get("/billing/invoice/{customer_id}")
def billing_invoice(customer_id: str, date_from: str, date_to: str):
    try:
        f = datetime.fromisoformat(date_from.replace("Z","")).astimezone(timezone.utc)
        t = datetime.fromisoformat(date_to.replace("Z","")).astimezone(timezone.utc)
    except Exception:
        raise HTTPException(400,"use ISO datetimes, e.g. 2025-08-17T00:00:00Z")
    if t <= f:
        raise HTTPException(400,"date_to must be after date_from")

    # For mock: bill = sum of container runtime (hours) in window * base rate
    total_hours = 0.0
    lines = []
    for c in CONTAINERS.values():
        if c["customer_id"] != customer_id: 
            continue
        start = c["started_at"]
        end = c["destroyed_at"] or now_utc()
        # overlap with window
        s = max(start, f)
        e = min(end, t)
        if e > s:
            hours = (e - s).total_seconds() / 3600.0
            total_hours += hours
            lines.append({
                "container_id": c["container_id"],
                "image": c["image"],
                "hours_in_window": round(hours,4),
                "cost_usd": round(hours * USAGE_RATES["base.container_hour"], 4)
            })

    total_cost = round(total_hours * USAGE_RATES["base.container_hour"], 4)
    return {
        "customer_id": customer_id,
        "period": {"from": f.isoformat(), "to": t.isoformat()},
        "rate": {"base.container_hour": USAGE_RATES["base.container_hour"]},
        "summary": {"containers": len(lines), "total_hours": round(total_hours,4), "total_cost_usd": total_cost},
        "lines": lines
    }

# ===== Scenario 5: DB fetch (tables: containers/events/violations) =====
@app.get("/db/fetch")
def db_fetch(table: Literal["containers","events","violations"]):
    if table == "containers":
        return {"rows": list(CONTAINERS.values())}
    if table == "events":
        return {"rows": EVENTS}
    if table == "violations":
        return {"rows": VIOLATIONS}
    raise HTTPException(400,"unknown table")

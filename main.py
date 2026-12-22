import sqlite3
from datetime import datetime
from typing import Optional
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from fastapi.responses import HTMLResponse, FileResponse

app = FastAPI(title="LossGuard AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_PATH = "lossguard.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id TEXT NOT NULL,
            register_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            amount REAL DEFAULT 0.0,
            risk_score INTEGER DEFAULT 0,
            flagged INTEGER DEFAULT 0,
            reason TEXT,
            timestamp TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


class POSEvent(BaseModel):
    store_id: str
    register_id: str
    event_type: str
    amount: Optional[float] = 0.0


def score_event(event: POSEvent):
    score = 15
    reason = "Normal transaction activity"

    if event.event_type == "no_sale_drawer_open":
        score = 82
        reason = "Drawer opened with no corresponding sale"
    elif event.event_type == "cash_mismatch":
        score = 75
        reason = "Expected and recorded cash balance do not match"
    elif event.event_type == "transaction_void" and (event.amount or 0) >= 40:
        score = 68
        reason = f"High-value transaction void (${event.amount:.2f})"
    elif event.event_type == "drawer_open_long":
        score = 63
        reason = "Drawer open longer than threshold"

    flagged = 1 if score >= 60 else 0
    return score, flagged, reason


@app.get("/")
def root():
    return {"status": "ok", "service": "LossGuard AI Backend"}


@app.post("/api/events")
def ingest_event(event: POSEvent):
    risk_score, flagged, reason = score_event(event)
    ts = datetime.utcnow().strftime("%d %b, %H:%M:%S")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO events (store_id, register_id, event_type, amount, risk_score, flagged, reason, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event.store_id,
            event.register_id,
            event.event_type,
            event.amount or 0.0,
            risk_score,
            flagged,
            reason,
            ts,
        ),
    )
    event_id = cur.lastrowid
    conn.commit()
    conn.close()

    return {
        "id": event_id,
        "store_id": event.store_id,
        "register_id": event.register_id,
        "event_type": event.event_type,
        "amount": event.amount or 0.0,
        "risk_score": risk_score,
        "flagged": bool(flagged),
        "reason": reason,
        "timestamp": ts,
    }


@app.get("/api/dashboard")
def get_dashboard():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT * FROM events ORDER BY id DESC LIMIT 25").fetchall()
    conn.close()

    events = [dict(r) for r in rows]
    open_alerts = sum(1 for e in events if e["flagged"])
    flagged_exposure = round(sum(e["amount"] for e in events if e["flagged"]), 2)

    return {
        "status": "ok",
        "open_alerts": open_alerts,
        "flagged_exposure": flagged_exposure,
        "events": events,
    }
@app.get("/app", response_class=HTMLResponse)
def serve_frontend():
    html_path = Path(__file__).resolve().parent / "index.html"
    if html_path.exists():
        return FileResponse(html_path, media_type="text/html")
    return "<h2>Place index.html next to Main .py</h2>"

from adapters.simulator import generate
from rules.refunds import check_refunds
from rules.settlement import check_settlement


@app.get("/api/discrepancies")
def get_discrepancies():
    transactions, batches, _ = generate()
    alerts = []
    for refund, reason in check_refunds(transactions):
        alerts.append({"store": refund.store_id,
                       "reference": refund.transaction_id, "reason": reason})
    for store, reference, reason in check_settlement(transactions, batches):
        alerts.append({"store": store, "reference": reference, "reason": reason})
    from rules.anomalies import check_anomalies
    for store, reference, reason in check_anomalies(transactions):
        alerts.append({"store": store, "reference": reference, "reason": reason})
    return alerts


@app.get("/api/discrepancy-summary")
def get_discrepancy_summary():
    transactions, batches, _ = generate()
    by_id = {t.transaction_id: t for t in transactions}
    lines = {l.processor_reference: l for b in batches for l in b.lines}
    rows = get_discrepancies()
    for row in rows:
        ref, reason = row["reference"], row["reason"]
        if ref in by_id:
            t = by_id[ref]
            amount = t.amount_cents
            if reason == "Amount changed after the sale":
                amount = abs(by_id[t.original_transaction_id].amount_cents - amount)
        elif ref in lines:
            amount = lines[ref].amount_cents
        else:
            amount = sum(t.amount_cents for t in transactions if t.sale_id == ref)
        row["amount_cents"] = amount
        if "refund" in reason.lower() or "voided" in reason:
            row["severity"] = "High"
        elif "3 or more" in reason:
            row["severity"] = "Low"
        else:
            row["severity"] = "Medium"
    order = {"High": 0, "Medium": 1, "Low": 2}
    return sorted(rows, key=lambda r: (order[r["severity"]], -r["amount_cents"]))


from rules.cash import cash_risk


@app.get("/api/cash-risk")
def get_cash_risk():
    return cash_risk()

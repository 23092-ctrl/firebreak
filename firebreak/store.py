"""Incident store: SQLite state + hash-chained events written in ONE transaction with every state change.

Chain: h_i = SHA-256(h_{i-1} || canonical_json(event_i)), h_0 = SHA-256("FIREBREAK-GENESIS" || incident_id).
Tamper-evident given a trusted head hash (shown in the UI and the postmortem); not tamper-proof.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import threading
import time
import uuid

SECRET = [re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}"), re.compile(r"(?i)(api[_-]?key|authorization|x-api-key)\s*[:=]\s*\S+"),
          re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), re.compile(r"github_pat_[A-Za-z0-9_]{20,}")]

TRANSITIONS = {
    "DETECTED": {"DIAGNOSING", "CLOSED_FALSE_ALARM"},
    "DIAGNOSING": {"REMEDIATING", "ESCALATED", "FAILED"},
    "REMEDIATING": {"SHADOW_VERIFYING", "ESCALATED", "FAILED"},
    "SHADOW_VERIFYING": {"GATED", "REMEDIATING", "FAILED"},
    "GATED": {"PROMOTING", "AWAITING_APPROVAL", "REMEDIATING", "ESCALATED"},
    "AWAITING_APPROVAL": {"PROMOTING", "REMEDIATING", "ESCALATED"},
    "PROMOTING": {"VERIFYING_RECOVERY", "FAILED"},
    "VERIFYING_RECOVERY": {"RESOLVED", "REMEDIATING", "ESCALATED"},
}
TERMINAL = {"RESOLVED", "ESCALATED", "FAILED", "CLOSED_FALSE_ALARM"}


class InvalidTransition(Exception):
    pass


def canonical(o) -> str:
    return json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def redact(o):
    if isinstance(o, str):
        for p in SECRET:
            o = p.sub("[REDACTED]", o)
        return o
    if isinstance(o, dict):
        return {k: redact(v) for k, v in o.items()}
    if isinstance(o, list):
        return [redact(v) for v in o]
    return o


def genesis(inc: str) -> str:
    return hashlib.sha256(f"FIREBREAK-GENESIS{inc}".encode()).hexdigest()


class Store:
    def __init__(self, path: str):
        self.db = sqlite3.connect(path, isolation_level=None, check_same_thread=False, timeout=10)
        self.lock = threading.RLock()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS incident(id TEXT PRIMARY KEY, state TEXT, created REAL, scenario TEXT, agent TEXT);
            CREATE TABLE IF NOT EXISTS step(key TEXT PRIMARY KEY, result TEXT);
            CREATE TABLE IF NOT EXISTS event(incident TEXT, seq INTEGER, body TEXT, hash TEXT, PRIMARY KEY(incident, seq));""")

    def create(self, agent: str, scenario: str = "") -> str:
        inc = f"INC-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:4]}"
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("INSERT INTO incident VALUES (?,?,?,?,?)", (inc, "DETECTED", time.time(), scenario, agent))
                self._append(inc, dict(type="state", to="DETECTED"))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK"); raise
        return inc

    def state(self, inc: str) -> str | None:
        with self.lock:
            r = self.db.execute("SELECT state FROM incident WHERE id=?", (inc,)).fetchone()
            return r and r[0]

    def _append(self, inc: str, ev: dict):
        row = self.db.execute("SELECT seq, hash FROM event WHERE incident=? ORDER BY seq DESC LIMIT 1", (inc,)).fetchone()
        seq, prev = (row[0] + 1, row[1]) if row else (0, genesis(inc))
        body = redact(dict(ev, seq=seq, incident_id=inc, ts=round(time.time(), 3)))
        h = hashlib.sha256((prev + canonical(body)).encode()).hexdigest()
        self.db.execute("INSERT INTO event VALUES (?,?,?,?)", (inc, seq, canonical(body), h))

    def event(self, inc: str, type_: str, **payload):
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self._append(inc, dict(type=type_, **payload)); self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK"); raise

    def transition(self, inc: str, to: str, **payload):
        with self.lock:
            cur = self.state(inc)
            if to not in TRANSITIONS.get(cur, set()):
                raise InvalidTransition(f"{cur} -> {to}")
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("UPDATE incident SET state=? WHERE id=?", (to, inc))
                self._append(inc, dict(type="state", frm=cur, to=to, **payload))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK"); raise

    def step(self, inc: str, name: str, inputs, fn):
        """Idempotent step keyed by inputs; a repeat returns the stored result without re-running fn."""
        key = f"{inc}:{name}:{hashlib.sha256(canonical(inputs).encode()).hexdigest()[:16]}"
        with self.lock:
            r = self.db.execute("SELECT result FROM step WHERE key=?", (key,)).fetchone()
        if r:
            return json.loads(r[0])
        res = fn()
        with self.lock:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                self.db.execute("INSERT OR IGNORE INTO step VALUES (?,?)", (key, canonical(res)))
                self._append(inc, dict(type="step", name=name, key=key))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK"); raise
        return res

    def events(self, inc: str) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT body, hash FROM event WHERE incident=? ORDER BY seq", (inc,)).fetchall()
        return [dict(event=json.loads(b), hash=h) for b, h in rows]

    def incidents(self, limit=50) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT id, state, created, scenario, agent FROM incident ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [dict(id=i, state=s, created=c, scenario=sc, agent=a) for i, s, c, sc, a in rows]


def verify_chain(records: list[dict], inc: str, trusted_head: str | None = None) -> dict:
    prev = genesis(inc)
    for i, r in enumerate(records):
        if r["event"].get("seq") != i:
            return dict(ok=False, index=i, reason="sequence mismatch")
        h = hashlib.sha256((prev + canonical(r["event"])).encode()).hexdigest()
        if h != r["hash"]:
            return dict(ok=False, index=i, reason="hash mismatch (altered, inserted, removed or reordered)")
        prev = h
    if trusted_head and prev != trusted_head:
        return dict(ok=False, index=len(records), reason="head differs from trusted head (truncated or rewritten)")
    return dict(ok=True, n=len(records), head=prev)

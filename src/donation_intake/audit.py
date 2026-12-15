"""Step 7 – processing log in SQLite. Stores IDs, versions, decisions, token use — never donor details."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id TEXT NOT NULL,
    file_sha256 TEXT NOT NULL,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT,
    reason_codes TEXT,          -- JSON list of codes only, no values
    redaction_masked INTEGER,
    redaction_check_passed INTEGER,
    backend TEXT,
    models TEXT,
    pipeline_version TEXT,
    prompt_hash TEXT,
    git_commit TEXT,
    input_tokens INTEGER,
    output_tokens INTEGER,
    cache_read_tokens INTEGER,
    est_api_cost_usd REAL,
    duration_s REAL,
    email_mode TEXT,
    recipients_count INTEGER,
    error TEXT
);
"""


class AuditLog:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def record(self, row: dict[str, Any]) -> None:
        row = dict(row)
        if isinstance(row.get("reason_codes"), list):
            row["reason_codes"] = json.dumps(row["reason_codes"])
        if isinstance(row.get("models"), dict):
            row["models"] = json.dumps(row["models"])
        row.setdefault("finished_at", datetime.now().isoformat(timespec="seconds"))
        cols = ", ".join(row)
        qs = ", ".join("?" for _ in row)
        with self._conn() as c:
            c.execute(f"INSERT INTO runs ({cols}) VALUES ({qs})", list(row.values()))

    def all_rows(self) -> list[dict[str, Any]]:
        with self._conn() as c:
            c.row_factory = sqlite3.Row
            return [dict(r) for r in c.execute("SELECT * FROM runs ORDER BY id")]

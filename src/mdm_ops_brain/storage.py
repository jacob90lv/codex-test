from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .models import IngestedRecord


class JsonlStore:
    """Append-only JSON Lines store for easy local inspection."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, item: IngestedRecord) -> None:
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(item.to_dict(), sort_keys=True) + "\n")


class SqliteStore:
    """SQLite store for querying ingested MDM operations evidence."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mdm_records (
                    sha256 TEXT PRIMARY KEY,
                    source_path TEXT NOT NULL,
                    source_uri TEXT NOT NULL,
                    file_name TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    extracted_text TEXT NOT NULL,
                    entities_json TEXT NOT NULL,
                    workflow_node TEXT NOT NULL,
                    workflow_confidence REAL NOT NULL,
                    workflow_signals_json TEXT NOT NULL
                )
                """
            )

    def write(self, item: IngestedRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO mdm_records (
                    sha256, source_path, source_uri, file_name, observed_at, extracted_text,
                    entities_json, workflow_node, workflow_confidence, workflow_signals_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    item.sha256,
                    item.source_path,
                    item.source_uri,
                    item.file_name,
                    item.observed_at,
                    item.extracted_text,
                    json.dumps(item.entities, sort_keys=True),
                    item.workflow_node,
                    item.workflow_confidence,
                    json.dumps(item.workflow_signals),
                ),
            )

from __future__ import annotations
import sqlite3
import os
from typing import Set, Dict, Any
from logging import Logger
from .base_tracker import BaseStateTracker


class SqliteStateTracker(BaseStateTracker):
    """
    SQLite con tabla configurable por YAML:
      state_tracking:
        method: sqlite
        db_path: "data/state/state.db"
        sqlite_table: "CLIENTS_FILE_TRACKER"   # opcional (default: file_state)
    """
    def __init__(self, config: Dict[str, Any], logger: Logger):
        super().__init__(config, logger)
        self.db_path = self.config.get("db_path")
        self.table = self.config.get("table_name", "file_state")
        if not self.db_path:
            raise ValueError("state_tracking.sqlite requiere 'db_path'.")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._ensure_table()

    def _ensure_table(self):
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table} (
                    filename TEXT PRIMARY KEY,
                    status   TEXT NOT NULL,
                    rows_ok  INTEGER NOT NULL DEFAULT 0,
                    error    TEXT,
                    ts       DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def log_file_processing(self, filename: str, status: str, rows_ok: int, error: str):
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                f"""
                INSERT INTO {self.table}(filename, status, rows_ok, error, ts)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(filename) DO UPDATE SET
                    status=excluded.status,
                    rows_ok=excluded.rows_ok,
                    error=excluded.error,
                    ts=CURRENT_TIMESTAMP
                """,
                (filename, status, rows_ok, error),
            )
        self.logger.info(f"SQLite Tracker[{self.table}]: '{os.path.basename(filename)}' => {status}")

    def get_successfully_processed_files(self) -> Set[str]:
        with sqlite3.connect(self.db_path) as con:
            cur = con.execute(f"SELECT filename FROM {self.table} WHERE status = 'SUCCESS'")
            return {row[0] for row in cur.fetchall()}

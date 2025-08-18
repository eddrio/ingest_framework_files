
from __future__ import annotations
import sqlite3
from pathlib import Path
from typing import List

class SqliteStateTracker:
    def __init__(self, config: dict, logger):
        db_path = config.get("db_path")
        if not db_path:
            raise ValueError("La configuración para el tracker 'sqlite' debe incluir 'db_path'.")
        self.db_path = db_path
        self.logger = logger
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._ensure_tables()

    def _ensure_tables(self) -> None:
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS file_state (
                  filename TEXT PRIMARY KEY,
                  status   TEXT NOT NULL,
                  rows_ok  INTEGER NOT NULL DEFAULT 0,
                  error    TEXT,
                  ts       DATETIME DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def log_file_processing(self, filename: str, status: str, rows_ok: int, error: str) -> None:
        from pathlib import Path as _P
        with sqlite3.connect(self.db_path) as con:
            con.execute(
                """
                INSERT INTO file_state(filename, status, rows_ok, error, ts)
                VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(filename) DO UPDATE SET
                    status=excluded.status,
                    rows_ok=excluded.rows_ok,
                    error=excluded.error,
                    ts=CURRENT_TIMESTAMP
                """ ,
                (filename, status, rows_ok, error),
            )
        self.logger.info(f"SQLite Tracker: Registrado '{_P(filename).name}' con estado '{status}'.")

    def get_successfully_processed_files(self) -> List[str]:
        with sqlite3.connect(self.db_path) as con:
            cur = con.execute("SELECT filename FROM file_state WHERE status = 'SUCCESS'")
            return [row[0] for row in cur.fetchall()]

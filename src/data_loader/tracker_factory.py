
from __future__ import annotations
from typing import Any, Dict
from .tracking.sqlite_tracker import SqliteStateTracker

def get_tracker(job_cfg: Dict[str, Any], logger):
    ec = job_cfg.get("execution_control", {}) or {}
    cfg = (
        job_cfg.get("state_tracking")
        or job_cfg.get("state_tracker")
        or ec.get("state_tracking")
        or ec.get("state_tracker")
        or {}
    )

    method = (cfg.get("method") or cfg.get("kind") or "sqlite").lower()

    if method == "sqlite":
        db_path = cfg.get("db_path") or (cfg.get("sqlite", {}) or {}).get("path") or "data/state/state.db"
        logger.info("Fábrica: Creando tracker de estado de tipo 'sqlite'")
        return SqliteStateTracker({"db_path": db_path}, logger)

    raise ValueError(f"Tipo de tracker no soportado: {method}")

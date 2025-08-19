from typing import Dict, Any
from logging import Logger
from .tracking.base_tracker import BaseStateTracker
from .tracking.file_tracker import FileStateTracker
from .tracking.sqlite_tracker import SqliteStateTracker

TRACKER_REGISTRY = {
    "file": FileStateTracker,
    "sqlite": SqliteStateTracker,
}

def get_tracker(config: Dict[str, Any], logger: Logger) -> BaseStateTracker:
    tracking_config = config.get("state_tracking", {})
    method = (tracking_config.get("method") or "sqlite").lower()
    tracker_class = TRACKER_REGISTRY.get(method)
    if not tracker_class:
        raise ValueError(f"Método de seguimiento no soportado: '{method}'.")
    logger.info(f"Fábrica: Creando tracker de estado de tipo '{method}'")
    return tracker_class(tracking_config, logger)
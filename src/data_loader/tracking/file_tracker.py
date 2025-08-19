from __future__ import annotations
import os
from datetime import datetime
from typing import Set, Dict, Any
from logging import Logger
import pandas as pd
from .base_tracker import BaseStateTracker

class FileStateTracker(BaseStateTracker):
    """Tracker basado en archivo CSV (por archivo)."""
    def __init__(self, config: Dict[str, Any], logger: Logger):
        super().__init__(config, logger)
        self.log_path = self.config.get("log_file_path")
        if not self.log_path:
            raise ValueError("La configuración para el tracker 'file' debe incluir 'log_file_path'.")
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        self.use_full_path = bool(self.config.get("use_full_path", True))

    def _key(self, path: str) -> str:
        return path if self.use_full_path else os.path.basename(path)

    def get_successfully_processed_files(self) -> Set[str]:
        if not os.path.exists(self.log_path):
            return set()
        try:
            df = pd.read_csv(self.log_path)
        except Exception:
            return set()
        if df.empty:
            return set()
        return set(df.loc[df["status"] == "SUCCESS", "filekey"].astype(str).unique())

    def log_file_processing(self, file_path: str, status: str, row_count: int, message: str):
        entry = {
            "filekey": self._key(file_path),
            "status": status,
            "processed_at": datetime.now().isoformat(timespec="seconds"),
            "row_count": int(row_count or 0),
            "message": message or "",
        }
        write_header = not os.path.exists(self.log_path)
        pd.DataFrame([entry]).to_csv(self.log_path, mode="a", header=write_header, index=False)
        self.logger.info(f"File Tracker: Registrado '{os.path.basename(file_path)}' con estado '{status}'.")

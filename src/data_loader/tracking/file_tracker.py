from __future__ import annotations
import pandas as pd
import os
from datetime import datetime
from typing import Set, Dict, Any
from logging import Logger
from .base_tracker import BaseStateTracker


class FileStateTracker(BaseStateTracker):
    """CSV local para auditar por archivo."""
    def __init__(self, config: Dict[str, Any], logger: Logger):
        super().__init__(config, logger)
        self.log_path = self.config.get("log_file_path")
        if not self.log_path:
            raise ValueError("state_tracking.file requiere 'log_file_path'.")
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

    def get_successfully_processed_files(self) -> Set[str]:
        if not os.path.exists(self.log_path):
            return set()
        df = pd.read_csv(self.log_path)
        if df.empty:
            return set()
        successful_df = df[df["status"] == "SUCCESS"]
        return set(successful_df["filepath"].unique())

    def log_file_processing(self, file_path: str, status: str, row_count: int, message: str):
        log_entry = {
            "filepath": file_path,
            "status": status,
            "processed_at": datetime.now().isoformat(),
            "row_count": row_count,
            "message": message,
        }
        should_write_header = not os.path.exists(self.log_path)
        pd.DataFrame([log_entry]).to_csv(self.log_path, mode="a", header=should_write_header, index=False)
        self.logger.info(f"File Tracker: Registrado '{os.path.basename(file_path)}' con estado '{status}'.")

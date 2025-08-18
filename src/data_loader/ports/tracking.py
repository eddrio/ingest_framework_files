
from __future__ import annotations
from typing import Protocol, List

class StateTracker(Protocol):
    def log_file_processing(self, filename: str, status: str, rows_ok: int, error: str) -> None: ...
    def get_successfully_processed_files(self) -> List[str]: ...

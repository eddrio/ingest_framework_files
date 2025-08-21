from __future__ import annotations
from pathlib import Path
from typing import Iterator, Dict, Any
from logging import Logger
import glob


class FileDiscoverer:
    def __init__(self, job_cfg: Dict[str, Any], logger: Logger):
        self.cfg = job_cfg or {}
        self.logger = logger

        src = self.cfg.get("file_source", {}) or {}
        self.path_pattern = src.get("path_pattern")
        if not self.path_pattern:
            raise ValueError("file_source.path_pattern es obligatorio.")

    def iter_files(self) -> Iterator[Path]:
        matches = glob.glob(self.path_pattern)
        matches.sort()
        for m in matches:
            p = Path(m)
            if p.is_file():
                yield p

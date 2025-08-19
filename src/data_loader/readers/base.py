# src/data_loader/readers/base.py
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
import pandas as pd
from typing import Iterator, Mapping, Any
from logging import Logger

class BaseReader(ABC):
    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger: Logger, options: Dict[str, Any] | None = None):
        self.path = Path(path)
        self.schema_cfg = schema_cfg or {}
        self.logger = logger
        self.options = options or {}

    @abstractmethod
    def read(self) -> Iterator[pd.DataFrame]:
        ...

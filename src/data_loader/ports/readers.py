from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Dict, Any
import pandas as pd
from logging import Logger


class BaseReader(ABC):
    """
    Port: define la interfaz de lectura en batches.
    Todos los readers deben aceptar **options para flexibilidad (DIP).
    """
    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger: Logger, **options):
        self.path = Path(path)
        self.schema_cfg = schema_cfg or {}
        self.logger = logger
        self.options: Dict[str, Any] = options or {}

    @abstractmethod
    def read(self) -> Iterator[pd.DataFrame]:
        """Devuelve dataframes (batches). Para Excel normalmente será un único batch."""
        ...

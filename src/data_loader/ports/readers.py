# src/data_loader/ports/readers.py
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Any, Iterator
from logging import Logger
import pandas as pd  # solo para type hints de read()

class BaseReader(ABC):
    """
    Clase base para lectores de archivos.
    - path: ruta del archivo a leer
    - schema_cfg: configuración del esquema declarativo (tipos, formatos, etc.)
    - logger: logger de la app
    - options: dict con opciones específicas del lector (sep, encoding, sheet_name, etc.)
    """
    def __init__(
        self,
        path: Path,
        schema_cfg: Dict[str, Any],
        logger: Logger,
        options: Dict[str, Any] | None = None
    ) -> None:
        self.path = Path(path)
        self.schema_cfg = schema_cfg or {}
        self.logger = logger
        self.options: Dict[str, Any] = options or {}

    @abstractmethod
    def read(self) -> Iterator[pd.DataFrame]:
        """Debe devolver un iterador de DataFrames (uno por batch/hoja)."""
        raise NotImplementedError

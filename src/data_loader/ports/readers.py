# src/data_loader/ports/readers.py
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Mapping, Any, Dict
from logging import Logger
import pandas as pd


class BaseReader(ABC):
    """
    Contrato para lectores de archivos.
    Implementaciones: CsvReader, ExcelReader, XlsbReader, ParquetReader, etc.

    Firma estandarizada:
      __init__(path: Path, schema_cfg: Mapping[str, Any], logger: Logger)

    - schema_cfg puede incluir "_reader_options" con opciones específicas del lector
      (p.ej. sep, encoding, thousands, decimal...).
    """
    def __init__(self, path: Path, schema_cfg: Mapping[str, Any], logger: Logger):
        self.path = Path(path)
        self.schema_cfg: Dict[str, Any] = dict(schema_cfg or {})
        self.logger = logger
        self.options: Dict[str, Any] = dict(self.schema_cfg.get("_reader_options", {}))

    @abstractmethod
    def read(self) -> Iterator[pd.DataFrame]:
        """Debe renderear uno o más DataFrames (paginado/por hoja/etc.)."""
        ...


# Alias opcional si algún módulo antiguo importaba Reader
Reader = BaseReader

__all__ = ["BaseReader", "Reader"]

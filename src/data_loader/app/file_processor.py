from __future__ import annotations
from pathlib import Path
from typing import Iterator, Optional, Tuple, Any
import pandas as pd

from ..ports.readers import BaseReader
from ..reader_factory import build_reader_factory
from ..processing.transformer import Transformer


class FileProcessor:
    def __init__(self, job_cfg: dict, logger: Any, reader_factory=None):
        self.job_cfg = job_cfg
        self.logger = logger

        fs_cfg = job_cfg.get("file_source", {}) or {}
        self.schema_cfg = fs_cfg.get("schema", {}) or {}

        # build_reader_factory(schema, logger) devuelve una función que toma sólo (path)
        self.reader_factory = reader_factory or build_reader_factory(self.schema_cfg, logger)

        # Archivo actual (para calcular md_user_load a partir del mtime)
        self._current_file: Optional[Path] = None

    def read_batches(self, file_path: Path) -> Iterator[pd.DataFrame]:
        """Crea el reader del archivo y va devolviendo los DataFrames."""
        self._current_file = Path(file_path)
        reader: BaseReader = self.reader_factory(file_path)
        yield from reader.read()

    def transform(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """Instancia Transformer por archivo (usa _current_file)."""
        if self._current_file is None:
            raise RuntimeError("No hay archivo actual. Llama a read_batches(file_path) primero.")
        transformer = Transformer(self.schema_cfg, self._current_file, self.logger)
        return transformer.transform(df)

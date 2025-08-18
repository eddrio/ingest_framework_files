from __future__ import annotations

from typing import Any, Callable, Iterator
from logging import Logger
import pandas as pd

from src.data_loader.processing.transformer import Transformer


class FileProcessor:
    """
    Orquesta la lectura por lotes y la transformación de DataFrames
    usando el Transformer. Se apoya en una fábrica de lectores.
    """

    def __init__(self, job_cfg: dict, logger: Logger, reader_factory: Callable):
        self.job_cfg = job_cfg
        self.logger = logger
        self.reader_factory = reader_factory

        fs_cfg = job_cfg.get("file_source", {}) or {}
        self.schema_cfg = fs_cfg.get("schema") or {}
        self.reader_options = fs_cfg.get("options") or {}

        # Config de transformación (metadatos, hash, BK, etc.)
        self.transform_cfg = job_cfg.get("transform") or {}

        # ⚠️ Orden correcto: (schema_cfg, logger, transform_cfg)
        self.transformer = Transformer(self.schema_cfg, logger, self.transform_cfg)

        self._current_file: str | None = None

    def read_batches(self, file_path: str) -> Iterator[pd.DataFrame]:
        """
        Crea un reader para file_path y va rindiendo DataFrames (batches).
        """
        self._current_file = file_path
        # La fábrica debe aceptar (path, schema_cfg, logger)
        reader: Any = self.reader_factory(file_path, self.schema_cfg, self.logger)
        for df in reader.read():
            yield df

    def transform(self, df: pd.DataFrame):
        """
        Aplica transformación completa y devuelve (good_df, bad_df).
        """
        return self.transformer.transform(df, current_file=self._current_file)

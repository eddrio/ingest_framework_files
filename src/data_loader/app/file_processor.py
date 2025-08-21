from __future__ import annotations
from typing import Iterator, Tuple, Callable
from pathlib import Path
import pandas as pd
from logging import Logger
from src.data_loader.ports.readers import BaseReader
from src.data_loader.processing.transformer import Transformer


class FileProcessor:
    def __init__(self, job_cfg: dict, logger: Logger, reader_factory: Callable[[Path], BaseReader]):
        self.job_cfg = job_cfg or {}
        self.logger = logger
        self.reader_factory = reader_factory

        self.schema_cfg = (self.job_cfg.get("file_source", {}) or {}).get("schema", {}) or {}
        self.transform_cfg = self.job_cfg.get("transform", {}) or {}
        self.transformer = Transformer(self.schema_cfg, self.transform_cfg, logger)

        self._current_file: Path | None = None

    def read_batches(self, file_path: Path) -> Iterator[pd.DataFrame]:
        self._current_file = Path(file_path)
        reader: BaseReader = self.reader_factory(self._current_file)
        for df in reader.read():
            yield df

    def transform(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        return self.transformer.transform(df, current_file=self._current_file)

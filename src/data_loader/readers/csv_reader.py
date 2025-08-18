from __future__ import annotations

from pathlib import Path
from typing import Iterator, Dict, Any, Optional
from logging import Logger

import pandas as pd

from src.data_loader.ports.readers import BaseReader


class CsvReader(BaseReader):
    """
    Lector CSV configurable:
    - Usa 'options' del YAML (sep, encoding, na_values, etc.)
    - Respeta schema.thousands y schema.decimal
    """

    def __init__(self, path: Path, schema_cfg: Dict, logger: Logger, **reader_options: Any) -> None:
        self.path = path
        self.schema = schema_cfg or {}
        self.logger = logger
        self.reader_options = reader_options or {}

    def read(self) -> Iterator[pd.DataFrame]:
        opts = self.reader_options.copy()

        sep: str = opts.pop("sep", ",")
        encoding: str = opts.pop("encoding", "utf-8")
        na_values = opts.pop("na_values", None)

        # Del schema (no siempre vienen en options)
        thousands: Optional[str] = self.schema.get("thousands")
        decimal: Optional[str] = self.schema.get("decimal", ".")

        self.logger.info(f"Fábrica de lectores: creando lector 'csv' para {self.path}")

        df = pd.read_csv(
            self.path,
            sep=sep,
            encoding=encoding,
            na_values=na_values,
            engine="python",       # tolerante con separadores/escape
            thousands=thousands,
            decimal=decimal,
        )

        yield df

# src/data_loader/readers/csv_reader.py
from __future__ import annotations
from typing import Iterator, Any, Dict
import pandas as pd
from src.data_loader.ports.readers import BaseReader
from src.data_loader.utils.schema_types import csv_read_args_from_schema

class CsvReader(BaseReader):
    def read(self) -> Iterator[pd.DataFrame]:
        opts: Dict[str, Any] = dict(self.options or {})
        self.logger.info(f"Fábrica de lectores: creando lector 'csv' para {self.path}")

        dtype_map, parse_dates, extras = csv_read_args_from_schema(self.schema_cfg)

        # Mezclamos con opciones del YAML (sep, encoding, na_values, etc.)
        read_kwargs: Dict[str, Any] = {}
        read_kwargs.update(opts)               # sep, encoding, na_values, etc.
        read_kwargs.update(extras)             # thousands, decimal desde schema
        read_kwargs["dtype"] = dtype_map or None
        read_kwargs["parse_dates"] = parse_dates or None

        # Nota: si en tu YAML pones keep_default_na=False, respétalo en opts.
        df = pd.read_csv(self.path, **{k: v for k, v in read_kwargs.items() if v is not None})
        yield df

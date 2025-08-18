# src/data_loader/readers/parquet_reader.py
from __future__ import annotations
from typing import Iterator
import pandas as pd

from src.data_loader.ports.readers import BaseReader


class ParquetReader(BaseReader):
    """
    Lee .parquet (o .pq). Usa el engine disponible (pyarrow o fastparquet).
    """
    def read(self) -> Iterator[pd.DataFrame]:
        self.logger.info(f"Fábrica de lectores: creando lector 'parquet' para {self.path}")
        df = pd.read_parquet(self.path)
        yield df

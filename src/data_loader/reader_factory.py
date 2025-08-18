from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict
from logging import Logger

from src.data_loader.ports.readers import BaseReader
from src.data_loader.readers.csv_reader import CsvReader
from src.data_loader.readers.excel_reader import ExcelReader
from src.data_loader.readers.parquet_reader import ParquetReader


def build_reader_factory(job_cfg: Dict, logger: Logger) -> Callable[[Path, Dict, Logger], BaseReader]:
    """
    Devuelve una función factory(path, schema_cfg, logger) -> BaseReader
    que elige el lector según la extensión y pasa las 'options' del YAML
    solo a los lectores que las entienden (CSV).
    """
    fs_cfg = job_cfg.get("file_source", {}) or {}
    options = fs_cfg.get("options", {}) or {}

    def factory(path: Path, schema_cfg: Dict, log: Logger) -> BaseReader:
        suffix = path.suffix.lower()

        if suffix in (".csv", ".txt"):
            # Solo CSV necesita options como sep, encoding, na_values, etc.
            return CsvReader(path, schema_cfg, log, **options)

        if suffix in (".xlsx", ".xls", ".xlsm", ".xlsb"):
            # Para Excel, no pasamos options de CSV (p. ej. sep) para evitar errores.
            return ExcelReader(path, schema_cfg, log)

        if suffix in (".parquet", ".pq"):
            return ParquetReader(path, schema_cfg, log)

        raise ValueError(f"Formato de archivo no soportado: {suffix}")

    return factory

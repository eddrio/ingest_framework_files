from __future__ import annotations
from pathlib import Path
from typing import Dict, Any, Callable
from logging import Logger

from src.data_loader.ports.readers import BaseReader
from src.data_loader.readers.csv_reader import CsvReader
from src.data_loader.readers.excel_reader import ExcelReader
# Si usas parquet, crea ParquetReader similar y descomenta:
# from src.data_loader.readers.parquet_reader import ParquetReader


def build_reader_factory(job_cfg: Dict[str, Any], logger: Logger, options: Dict[str, Any]) -> Callable[[Path], BaseReader]:
    """
    Retorna una factory(path) que crea el reader correcto.
    Si `file_source.type` está fijo, lo usamos. Si no, se decide por extensión.
    """
    schema_cfg = (job_cfg.get("file_source", {}) or {}).get("schema", {}) or {}
    file_type = (job_cfg.get("file_source", {}) or {}).get("type")

    def factory(path: Path) -> BaseReader:
        nonlocal file_type
        suffix = path.suffix.lower()

        if file_type:
            t = file_type.lower()
            if t == "csv":
                return CsvReader(path, schema_cfg, logger, **options)
            if t in ("xlsx", "xls", "excel"):
                return ExcelReader(path, schema_cfg, logger, **options)
            if t in ("parquet", "pq"):
                raise ValueError("ParquetReader no implementado en este refactor.")
            raise ValueError(f"Tipo de archivo no soportado (file_source.type): {t}")

        # Por extensión (fallback)
        if suffix in (".csv", ".txt"):
            return CsvReader(path, schema_cfg, logger, **options)
        if suffix in (".xlsx", ".xls", ".xlsm", ".xlsb"):
            return ExcelReader(path, schema_cfg, logger, **options)
        if suffix in (".parquet", ".pq"):
            raise ValueError("ParquetReader no implementado en este refactor.")
        raise ValueError(f"Formato de archivo no soportado: {suffix}")

    return factory

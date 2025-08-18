from __future__ import annotations
from pathlib import Path
from typing import Callable, Any, Dict

from .ports.readers import BaseReader
from .readers.csv_reader import CsvReader
from .readers.excel_reader import ExcelReader
from .readers.xlsb_reader import XlsbReader
from .readers.parquet_reader import ParquetReader


def build_reader_factory(schema_cfg: Dict[str, Any], logger: Any) -> Callable[[Path], BaseReader]:
    """
    Devuelve una función factory(path) que decide el lector según la extensión.
    'schema_cfg' y 'logger' se capturan en el cierre para no volver a pasarlos.
    """
    def factory(path: Path) -> BaseReader:
        suffix = path.suffix.lower()
        if suffix in {".csv", ".txt"}:
            logger.info(f"Fábrica de lectores: creando lector 'csv' para {path}")
            return CsvReader(path, schema_cfg, logger)
        if suffix in {".xlsx", ".xls"}:
            logger.info(f"Fábrica de lectores: creando lector 'xlsx' para {path}")
            return ExcelReader(path, schema_cfg, logger)
        if suffix == ".xlsb":
            logger.info(f"Fábrica de lectores: creando lector 'xlsb' para {path}")
            return XlsbReader(path, schema_cfg, logger)
        if suffix == ".parquet":
            logger.info(f"Fábrica de lectores: creando lector 'parquet' para {path}")
            return ParquetReader(path, schema_cfg, logger)
        raise ValueError(f"Formato no soportado para el archivo: {path.name}")

    return factory

# src/data_loader/readers/excel_reader.py
from __future__ import annotations
from typing import Iterator, Dict, Any
from pathlib import Path
import pandas as pd
from logging import Logger
from src.data_loader.ports.readers import BaseReader


class ExcelReader(BaseReader):
    """
    Lector Excel (.xlsx/.xls). Lee todas las columnas como texto (str)
    para preservar datos originales (ej. ceros a la izquierda) y evitar
    la inferencia de tipos del motor de lectura.
    """

    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger: Logger, **options):
        super().__init__(path, schema_cfg, logger, **options)

        fs_opts = self.options.copy()
        self.sheet_name = fs_opts.pop("sheet_name", 0)  # Leer primera hoja por defecto
        self.engine = fs_opts.pop("engine", "openpyxl")
        self.read_kwargs = fs_opts

    def read(self) -> Iterator[pd.DataFrame]:
        self.logger.info(f"Creando lector 'excel' para {self.path}. Todas las columnas se leerán como texto.")

        read_args = self.read_kwargs.copy()
        read_args["sheet_name"] = self.sheet_name
        read_args["engine"] = self.engine
        # Forzar todas las columnas a string para una validación segura
        read_args["dtype"] = str
        # Los converters ya no son necesarios si usamos dtype=str

        try:
            df = pd.read_excel(self.path, **read_args)
            yield df
        except Exception:
            self.logger.exception(f"Error leyendo el Excel {self.path.name}")
            raise
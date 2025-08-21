from __future__ import annotations
from typing import Iterator, Dict, Any, List, Callable
from pathlib import Path
import pandas as pd
from logging import Logger
from src.data_loader.ports.readers import BaseReader


def _schema_string_cols(schema_cfg: Dict[str, Any]) -> List[str]:
    cols = (schema_cfg or {}).get("columns", {})
    return [c for c, meta in cols.items() if str(meta.get("type", "")).lower() == "string"]


def _make_string_converters(columns: List[str]) -> Dict[str, Callable]:
    """Fuerza string para conservar ceros a la izquierda."""
    def to_str(x):
        if pd.isna(x):
            return None
        return str(x)
    return {c: to_str for c in columns}


class ExcelReader(BaseReader):
    """
    Lector Excel (.xlsx/.xls). Lee solo la hoja indicada o, si no se indica, la primera hoja.
    Usa converters para columnas string (derivadas del schema).
    """
    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger: Logger, **options):
        super().__init__(path, schema_cfg, logger, **options)

        # Extrae opciones reservadas y deja el resto para pasarlas a read_excel
        fs_opts = dict(self.options)
        self.sheet_name = fs_opts.pop("sheet_name", None)          # str | int | None
        self.engine = fs_opts.pop("engine", "openpyxl")            # openpyxl por defecto
        self.read_kwargs = fs_opts                                  # p.ej. header, skiprows, usecols, nrows,...

        # Converters basados en schema
        string_cols = _schema_string_cols(schema_cfg)
        self.converters = _make_string_converters(string_cols)

    def _first_sheet_name(self) -> str:
        xls = pd.ExcelFile(self.path, engine=self.engine)
        if not xls.sheet_names:
            raise ValueError(f"{self.path.name}: el archivo no contiene hojas")
        return xls.sheet_names[0]

    def read(self) -> Iterator[pd.DataFrame]:
        try:
            sheet = self.sheet_name if self.sheet_name is not None else self._first_sheet_name()
            if self.sheet_name is None:
                self.logger.info(f"Lector 'excel': usando primera hoja '{sheet}' de {self.path.name}")
            else:
                self.logger.info(f"Lector 'excel': usando hoja '{sheet}' de {self.path.name}")

            df = pd.read_excel(
                self.path,
                sheet_name=sheet,
                engine=self.engine,
                converters=self.converters,
                **self.read_kwargs,
            )
            yield df
        except Exception:
            self.logger.exception(f"Error leyendo Excel {self.path.name}")
            raise

# src/data_loader/readers/excel_reader.py
from __future__ import annotations
from typing import Iterator, Any, Dict, Iterable
import pandas as pd

from src.data_loader.ports.readers import BaseReader


class ExcelReader(BaseReader):
    """
    Lee un .xlsx. Si se provee options.sheet_name, usa ese; si no, itera todas las hojas.
    Usa engine="openpyxl".
    """
    def read(self) -> Iterator[pd.DataFrame]:
        opts: Dict[str, Any] = dict(self.options)
        sheet_opt = opts.get("sheet_name")  # str | int | list | None

        self.logger.info(f"Fábrica de lectores: creando lector 'xlsx' para {self.path}")

        if sheet_opt is not None:
            df = pd.read_excel(self.path, sheet_name=sheet_opt, engine="openpyxl")
            if isinstance(sheet_opt, (list, tuple)):
                for _, d in df.items():  # dict de hoja->df
                    yield d
            else:
                yield df
            return

        # Si no especifican hoja, iteramos todas
        xls = pd.ExcelFile(self.path, engine="openpyxl")
        for name in xls.sheet_names:
            yield pd.read_excel(self.path, sheet_name=name, engine="openpyxl")

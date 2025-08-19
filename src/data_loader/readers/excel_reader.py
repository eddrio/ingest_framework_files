# src/data_loader/readers/excel_reader.py
from __future__ import annotations
from typing import Iterator, Any, Dict
import pandas as pd
from src.data_loader.ports.readers import BaseReader
from src.data_loader.utils.schema_types import excel_converters_from_schema

class ExcelReader(BaseReader):
    """
    Lee .xlsx/.xls. Si options.sheet_name está presente, usa solo esa hoja; si no, recorre todas.
    Usa engine="openpyxl" para .xlsx.
    """
    def read(self) -> Iterator[pd.DataFrame]:
        opts: Dict[str, Any] = dict(self.options or {})
        sheet_opt = opts.pop("sheet_name", None)  # str | int | list | None
        self.logger.info(f"Fábrica de lectores: creando lector 'excel' para {self.path}")

        converters = excel_converters_from_schema(self.schema_cfg)

        # Si se especifica una hoja concreta (o lista)
        if sheet_opt is not None:
            df = pd.read_excel(self.path, sheet_name=sheet_opt, engine="openpyxl", converters=converters)
            if isinstance(sheet_opt, (list, tuple)):
                # df es un dict {sheet_name: DataFrame}
                for _, d in df.items():
                    yield d
            else:
                yield df
            return

        # Si no, iteramos todas las hojas
        xls = pd.ExcelFile(self.path, engine="openpyxl")
        for name in xls.sheet_names:
            dfi = pd.read_excel(self.path, sheet_name=name, engine="openpyxl", converters=converters)
            yield dfi

# src/data_loader/readers/xlsb_reader.py
from __future__ import annotations
from typing import Iterator, Any, Dict
import pandas as pd

from src.data_loader.ports.readers import BaseReader


class XlsbReader(BaseReader):
    """
    Lee .xlsb con engine='pyxlsb'. Requiere paquete 'pyxlsb'.
    """
    def read(self) -> Iterator[pd.DataFrame]:
        opts: Dict[str, Any] = dict(self.options)
        sheet_opt = opts.get("sheet_name")  # opcional

        self.logger.info(f"Fábrica de lectores: creando lector 'xlsb' para {self.path}")

        if sheet_opt is not None:
            df = pd.read_excel(self.path, sheet_name=sheet_opt, engine="pyxlsb")
            yield df
            return

        # Si no especifican hoja, pandas no lista bien nombres con pyxlsb, así que
        # por simplicidad intentamos "Sheet1" y dejamos que falle si no existe.
        try_names = ["Sheet1", 0]
        for name in try_names:
            try:
                yield pd.read_excel(self.path, sheet_name=name, engine="pyxlsb")
                break
            except Exception:
                continue

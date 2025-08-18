from __future__ import annotations
from pathlib import Path
import pandas as pd
from typing import Dict, Iterator, Any
from ..ports.readers import BaseReader

class CsvReader(BaseReader):
    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger):
        self.path = Path(path)
        self.schema_cfg = schema_cfg or {}
        self.logger = logger

    def read(self) -> Iterator[pd.DataFrame]:
        schema = self.schema_cfg or {}
        opts = (schema.get("options") or {})  # por si algún día lo inyectas aquí
        thousands = schema.get("thousands", None)
        decimal = schema.get("decimal", ".")
        na_values = schema.get("na_values") or opts.get("na_values") \
                    or ["", "NULL", "Null", "NaN", "N/A", "None", "-"]

        common_kwargs = {
            "sep": opts.get("sep", ";"),
            "encoding": opts.get("encoding", "utf-8"),
            "dtype": "object",                 # todo string primero
            "keep_default_na": True,
            "na_values": na_values,
            "engine": "python",                # tolerante con comillas/escapes
        }
        # Solo pasa 'thousands' y 'decimal' si tienen un char válido
        if isinstance(thousands, str) and len(thousands) == 1:
            common_kwargs["thousands"] = thousands
        if isinstance(decimal, str) and len(decimal) == 1:
            common_kwargs["decimal"] = decimal

        self.logger.debug(f"Leyendo CSV {self.path} con kwargs: {common_kwargs}")

        df = pd.read_csv(self.path, **common_kwargs)
        yield df
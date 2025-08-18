from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Tuple
import pandas as pd
import numpy as np
from datetime import datetime

@dataclass
class Transformer:
    schema_cfg: Dict[str, Any]
    file_path: Path
    logger: Any

    def _clean_null_like(self, v: Any) -> Any:
        if v is None:
            return None
        s = str(v).strip()
        if s == "" or s.upper() in {"NULL","N/A","NA","NONE","-"}:
            return None
        return v

    def _coerce_int(self, s: pd.Series) -> pd.Series:
        # quita espacios y separadores de miles antes de convertir
        thousands = self.schema_cfg.get("thousands")
        s2 = s.map(self._clean_null_like)
        s2 = s2.astype(str).str.strip()
        if isinstance(thousands, str) and len(thousands) == 1:
            s2 = s2.str.replace(thousands, "", regex=False)
        # vacío -> NaN
        s2 = s2.replace({"": np.nan})
        out = pd.to_numeric(s2, errors="coerce").dropna()
        return pd.to_numeric(s2, errors="coerce")  # devolver con NaN donde no pueda

    def _coerce_decimal(self, s: pd.Series) -> pd.Series:
        thousands = self.schema_cfg.get("thousands")
        decimal = self.schema_cfg.get("decimal", ".")
        s2 = s.map(self._clean_null_like)
        # para strings: strip, quita miles, unifica decimal
        def to_decimal(x):
            if x is None or (isinstance(x, float) and np.isnan(x)):
                return None
            if isinstance(x, (int, float, Decimal)):
                # convierte directamente (float -> str con punto)
                try:
                    return Decimal(str(x))
                except InvalidOperation:
                    return None
            sx = str(x).strip()
            if sx == "":
                return None
            if isinstance(thousands, str) and len(thousands) == 1:
                sx = sx.replace(thousands, "")
            if isinstance(decimal, str) and len(decimal) == 1 and decimal != ".":
                sx = sx.replace(decimal, ".")
            try:
                return Decimal(sx)
            except InvalidOperation:
                return None
        return s2.map(to_decimal)

    def _coerce_date(self, s: pd.Series, fmt: str) -> pd.Series:
        s2 = s.map(self._clean_null_like)
        # coercivo: lo que no matchee va a NaT
        return pd.to_datetime(s2, format=fmt, errors="coerce")

    def _apply_types(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        columns = (self.schema_cfg.get("columns") or {})
        date_default_fmt = self.schema_cfg.get("date_format") or "%Y-%m-%d"

        for col, spec in columns.items():
            if col not in out.columns:
                continue
            t = (spec or {}).get("type")
            if t == "int":
                out[col] = self._coerce_int(out[col])
            elif t == "decimal":
                out[col] = self._coerce_decimal(out[col])
            elif t == "date":
                fmt = (spec or {}).get("format") or date_default_fmt
                out[col] = self._coerce_date(out[col], fmt)
            elif t == "timestamp":
                # si viene string UTC/ISO, pandas lo parsea; si no, lo dejamos como está
                out[col] = pd.to_datetime(out[col], errors="coerce")
            else:
                # string/otros: limpia nulos “textuales”
                out[col] = out[col].map(self._clean_null_like)

        return out

    def _apply_mapping(self, df: pd.DataFrame) -> pd.DataFrame:
        mapping_mode = (self.schema_cfg.get("mapping_mode") or "lenient").lower()
        mapping = self.schema_cfg.get("column_mapping") or {}
        if not mapping:
            return df
        # mapping: {"source_name": target_name}
        rename_dict = {}
        for src, tgt in mapping.items():
            if src in df.columns:
                rename_dict[src] = tgt
            else:
                if mapping_mode == "strict":
                    raise KeyError(f"Column mapping estricto: falta columna de origen '{src}'.")
                else:
                    self.logger.warning(f"Mapping ignorado: no existe columna origen '{src}' en archivo.")
        return df.rename(columns=rename_dict)

    def _add_metadata(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        # md_user_load = fecha/hora de creación del archivo
        ts = datetime.fromtimestamp(self.file_path.stat().st_mtime)
        out["md_user_load"] = ts
        out["md_origin"] = str(self.file_path.name)
        # ejemplo de hash simple si lo usas
        # out["md_hash"] = ...
        return out

    def transform(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        # 1) aplica mapping
        df1 = self._apply_mapping(df)

        # 2) tipos
        df2 = self._apply_types(df1)

        # 3) metadata
        df3 = self._add_metadata(df2)

        # 4) split good/bad según columnas requeridas
        required = [c for c, spec in (self.schema_cfg.get("columns") or {}).items()
                    if (spec or {}).get("required")]
        if required:
            mask = df3[required].notna().all(axis=1)
        else:
            mask = pd.Series([True] * len(df3), index=df3.index)

        good = df3[mask].copy()
        bad = df3[~mask].copy()
        return good, bad

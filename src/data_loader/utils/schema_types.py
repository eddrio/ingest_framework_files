# src/data_loader/utils/schema_types.py
from __future__ import annotations
from typing import Dict, Any, Tuple, List, Callable
import pandas as pd

def _cols_by_type(schema_cfg: Dict[str, Any], t: str) -> List[str]:
    cols = schema_cfg.get("columns", {}) or {}
    return [name for name, meta in cols.items() if str(meta.get("type", "")).lower() == t]

def csv_read_args_from_schema(schema_cfg: Dict[str, Any]) -> Tuple[Dict[str, str], List[str], Dict[str, Any]]:
    """
    Devuelve (dtype_map, parse_dates, extras) para pd.read_csv a partir del schema.
    - dtype_map: para string/int/decimal
    - parse_dates: para date/timestamp
    - extras: thousands/decimal si están en el schema
    """
    dtype_map: Dict[str, str] = {}
    parse_dates: List[str] = []

    # strings
    for c in _cols_by_type(schema_cfg, "string"):
        dtype_map[c] = "string"

    # int (nullable)
    for c in _cols_by_type(schema_cfg, "int"):
        dtype_map[c] = "Int64"  # permite NA

    # decimal -> float64
    for c in _cols_by_type(schema_cfg, "decimal"):
        dtype_map[c] = "float64"

    # fechas y timestamps se parsean como fechas
    parse_dates += _cols_by_type(schema_cfg, "date")
    parse_dates += _cols_by_type(schema_cfg, "timestamp")

    extras = {}
    thousands = schema_cfg.get("thousands")
    if thousands:
        extras["thousands"] = thousands
    dec = schema_cfg.get("decimal")
    if dec:
        extras["decimal"] = dec

    return dtype_map, parse_dates, extras

def excel_converters_from_schema(schema_cfg: Dict[str, Any]) -> Dict[str, Callable]:
    """
    Devuelve 'converters' para pd.read_excel basados en el schema.
    Usamos converters especialmente para columnas string (p. ej. póliza) para preservar ceros a la izquierda.
    Para numéricas y fechas podemos dejar que Pandas tipe automáticamente y luego el Transformer homogeneiza.
    """
    converters: Dict[str, Callable] = {}

    # Forzamos SOLO strings aquí (lo crítico para Excel: pólizas, teléfonos, etc.)
    for c in _cols_by_type(schema_cfg, "string"):
        def _to_str(x):
            if pd.isna(x):
                return pd.NA
            return str(x)
        converters[c] = _to_str

    # Si quieres también convertir fecha/timestamp en el reader (opcional):
    # for c in _cols_by_type(schema_cfg, "date") + _cols_by_type(schema_cfg, "timestamp"):
    #     converters[c] = lambda x: pd.to_datetime(x, errors="coerce")

    return converters

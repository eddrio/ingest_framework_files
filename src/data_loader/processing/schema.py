
from __future__ import annotations
from typing import Any, Dict, Optional
import pandas as pd

_TRUTHY = {"1", "true", "t", "yes", "y", "si", "sí"}
_FALSY = {"0", "false", "f", "no", "n"}

def _strip_or_none(x: Any) -> Optional[str]:
    if x is None:
        return None
    s = str(x).strip()
    return s if s != "" else None

def _to_bool(x: Any) -> Optional[bool]:
    s = _strip_or_none(x)
    if s is None:
        return None
    s = s.lower()
    if s in _TRUTHY:
        return True
    if s in _FALSY:
        return False
    return None

def _to_number(x: Any, thousands: Optional[str], decimal: Optional[str]) -> Optional[float]:
    s = _strip_or_none(x)
    if s is None:
        return None
    if thousands:
        s = s.replace(thousands, "")
    if decimal and decimal != ".":
        s = s.replace(decimal, ".")
    try:
        return float(s)
    except ValueError:
        s2 = s.replace(".", "").replace(",", ".")
        try:
            return float(s2)
        except ValueError:
            return None

def _to_int(x: Any, thousands: Optional[str]) -> Optional[int]:
    s = _strip_or_none(x)
    if s is None:
        return None
    if thousands:
        s = s.replace(thousands, "")
    try:
        return int(s)
    except ValueError:
        try:
            return int(float(s))
        except ValueError:
            return None

def _to_datetime(x: Any, fmt: Optional[str]) -> Optional[pd.Timestamp]:
    s = _strip_or_none(x)
    if s is None:
        return None
    try:
        if fmt:
            return pd.to_datetime(s, format=fmt, errors="coerce")
        return pd.to_datetime(s, errors="coerce", infer_datetime_format=True)
    except Exception:
        return None

def coerce_df_by_schema(
    df: pd.DataFrame,
    schema: Dict[str, Dict[str, Any]] | None,
    *,
    thousands: Optional[str] = None,
    decimal: Optional[str] = None,
    date_format: Optional[str] = None,
) -> pd.DataFrame:
    if not schema or "columns" not in schema:
        return df

    out = df.copy()
    cols = schema.get("columns", {})
    for col, spec in cols.items():
        if col not in out.columns:
            continue
        t = (spec.get("type") or "string").lower()
        fmt = spec.get("format") or date_format

        if t == "string":
            out[col] = out[col].map(lambda x: None if _strip_or_none(x) is None else str(x))
        elif t in ("int", "integer"):
            out[col] = out[col].map(lambda x: _to_int(x, thousands)).astype("Int64")
        elif t in ("number", "float", "decimal"):
            out[col] = out[col].map(lambda x: _to_number(x, thousands, decimal))
        elif t in ("bool", "boolean"):
            out[col] = out[col].map(_to_bool).astype("boolean")
        elif t in ("date", "datetime", "timestamp"):
            out[col] = out[col].map(lambda x: _to_datetime(x, fmt))
        else:
            out[col] = out[col].map(lambda x: None if _strip_or_none(x) is None else str(x))

    return out

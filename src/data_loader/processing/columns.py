# src/data_loader/processing/columns.py
from __future__ import annotations
import re
import unicodedata
import pandas as pd
from typing import Dict, Optional

def _to_snake(name: str) -> str:
    if name is None:
        return ""
    s = str(name).strip()
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s

def normalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [_to_snake(c) for c in out.columns]
    return out

def apply_column_mapping(
    df: pd.DataFrame,
    mapping: Dict[str, str],
    *,
    logger: Optional[object] = None,
    mode: str = "lenient",  # "lenient" | "strict"
) -> pd.DataFrame:
    """
    Aplica mapeos definidos en YAML **solo cuando src != dst** (tras normalizar).
    - mode="lenient": si una columna source no existe en df, se omite con warning.
    - mode="strict": si una columna source no existe, lanza ValueError.
    """
    if not mapping:
        return df

    # Normaliza mapping y filtra identidades
    norm_map = {}
    for src, dst in mapping.items():
        s = _to_snake(src)
        d = _to_snake(dst)
        if s == d:
            # redundante; no hace nada
            if logger:
                logger.debug(f"Ignorando mapping redundante '{src}' → '{dst}'.")
            continue
        norm_map[s] = d

    if not norm_map:
        return df

    # Verificaciones y avisos
    missing_sources = [s for s in norm_map.keys() if s not in df.columns]
    if missing_sources:
        msg = f"column_mapping: columnas source no presentes tras normalización: {missing_sources}"
        if mode == "strict":
            raise ValueError(msg)
        if logger:
            logger.warning(msg + " (modo lenient: se omiten)")

    # Evitar colisiones: dos sources → mismo destino
    dst_counts = {}
    for d in norm_map.values():
        dst_counts[d] = dst_counts.get(d, 0) + 1
    collisions = [d for d, n in dst_counts.items() if n > 1]
    if collisions and logger:
        logger.warning(f"column_mapping: múltiples fuentes apuntan a {collisions}; el último rename prevalecerá.")

    # Construye rename solo con sources existentes
    rename_map = {s: d for s, d in norm_map.items() if s in df.columns}
    return df.rename(columns=rename_map)

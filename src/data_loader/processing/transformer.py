from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from datetime import datetime, date
from logging import Logger
from typing import Dict, List, Optional, Tuple


import numpy as np
import pandas as pd

# --------------------------------------------------------------------------------------
# Utilidades pequeñas
# --------------------------------------------------------------------------------------

def _safe_string(s: object) -> str:
    return "" if s is None or (isinstance(s, float) and np.isnan(s)) else str(s)


def _format_value_for_hash(
    val,
    null_token: str,
    date_format: str,
    case_mode: str = "none",
) -> str:
    # 1) Nulos primero: None, NaN y NaT (pd.isna cubre todos)
    if pd.isna(val):
        s = null_token
    # 2) Fechas/horas
    elif isinstance(val, (datetime, date)):
        s = val.strftime(date_format)
    elif isinstance(val, pd.Timestamp):
        # Por si viniera con tz; y doble check por seguridad
        if pd.isna(val):
            s = null_token
        else:
            s = val.strftime(date_format)
    # 3) Resto de tipos
    else:
        s = str(val)

    # Normalización de mayúsculas/minúsculas si aplica
    if case_mode == "lower":
        s = s.lower()
    elif case_mode == "upper":
        s = s.upper()

    return s


def _pick_hash_fn(name: str):
    name = (name or "sha256").lower()
    if name == "sha1":
        return hashlib.sha1
    if name == "md5":
        return hashlib.md5
    return hashlib.sha256


# --------------------------------------------------------------------------------------
# Transformer
# --------------------------------------------------------------------------------------

@dataclass
class _HashCfg:
    enabled: bool = False
    include: Optional[List[str]] = None
    exclude: List[str] = None
    algorithm: str = "sha256"
    null_token: str = "<NULL>"
    date_format: str = "%Y-%m-%d"
    case: str = "none"  # none|lower|upper


class Transformer:
    """
    - Aplica mapping (lenient/strict) si viene en schema.
    - Fuerza tipos según schema.columns (string/int/decimal/date/timestamp).
    - Calcula metadatos: md_user_load, md_origin.
    - Calcula md_hash si está habilitado (por config transform).
    - Separa good/bad vía Validator según columnas 'required: true'.

    La configuración de hashing y metadatos es opcional; si no se pasa,
    usa defaults razonables (md_user_load = ctime del archivo, md_origin = filename,
    business_key = ['sale_id'] si existe).
    """

    def __init__(
        self,
        schema_cfg: Dict,
        logger: Logger,
        transform_cfg: Optional[Dict] = None,
    ):
        self.schema_cfg = schema_cfg or {}
        self.logger = logger

        # ---- schema (mapping, formatos) ----
        self.mapping_mode: str = (self.schema_cfg.get("mapping_mode") or "lenient").lower()
        self.column_mapping: Dict[str, str] = self.schema_cfg.get("column_mapping") or {}
        self.thousands: Optional[str] = self.schema_cfg.get("thousands")
        self.decimal: Optional[str] = self.schema_cfg.get("decimal")
        self.default_date_fmt: str = self.schema_cfg.get("date_format") or "%Y-%m-%d"
        self.columns_spec: Dict[str, Dict] = self.schema_cfg.get("columns") or {}

        # ---- transform (metadatos + hash) ----
        transform_cfg = transform_cfg or {}
        self.md_user_load_from: str = (transform_cfg.get("md_user_load_from") or "file_ctime").lower()
        self.md_origin_template: str = transform_cfg.get("md_origin_template") or "{filename}"
        self.business_key: List[str] = transform_cfg.get("business_key") or []

        # Si no hay BK y existe sale_id, usarlo por defecto.
        if not self.business_key:
            self.business_key = ["sale_id"] if "sale_id" in self.columns_spec or True else []

        hcfg = transform_cfg.get("hash") or {}
        self.hash_cfg = _HashCfg(
            enabled=bool(hcfg.get("enabled", False)),
            include=hcfg.get("include"),
            exclude=hcfg.get("exclude") or [],
            algorithm=hcfg.get("algorithm", "sha256"),
            null_token=hcfg.get("null_token", "<NULL>"),
            date_format=hcfg.get("date_format", "%Y-%m-%d"),
            case=hcfg.get("case", "none"),
        )

        # el FileProcessor setea esto por archivo; también puede llegar por parámetro a transform()
        self.current_file: Optional[str] = None

    # -------------------------------------------------------------------------
    # API principal
    # -------------------------------------------------------------------------
    def transform(
        self,
        df: pd.DataFrame,
        current_file: Optional[str] = None,
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Devuelve (good_df, bad_df)
        """
        if current_file:
            self.current_file = current_file

        if df is None or df.empty:
            # Nada que validar/transformar
            return df, df

        # 1) Mapping de columnas
        df = self._apply_column_mapping(df)

        # 2) Tipado por schema
        df = self._coerce_by_schema(df)

        # 3) Metadatos
        self._set_md_user_load(df)
        self._set_md_origin(df)

        # 4) Hash
        self._compute_md_hash(df)

        # 5) Validación/split
        from .validator import Validator  # import tardío para evitar ciclos
        validator = Validator(self.schema_cfg, self.logger)
        good, bad = validator.split_good_bad(df)
        return good, bad

    # -------------------------------------------------------------------------
    # 1) Mapping de columnas
    # -------------------------------------------------------------------------
    def _apply_column_mapping(self, df: pd.DataFrame) -> pd.DataFrame:
        if not self.column_mapping:
            return df

        rename_map: Dict[str, str] = {}
        missing_sources: List[str] = []

        for src, dst in self.column_mapping.items():
            if src in df.columns:
                rename_map[src] = dst
            else:
                missing_sources.append(src)

        if missing_sources:
            msg = f"Column mapping: fuentes no encontradas: {missing_sources}"
            if self.mapping_mode == "strict":
                raise KeyError(msg)
            else:
                self.logger.warning(msg + " (modo lenient: se ignoran)")

        if rename_map:
            df = df.rename(columns=rename_map)

        return df

    # -------------------------------------------------------------------------
    # 2) Forzado de tipos
    # -------------------------------------------------------------------------
    def _coerce_by_schema(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Aplica coerción de tipos definida en schema.columns.
        Soporta: string, int, decimal, date, timestamp.
        """
        if not self.columns_spec:
            return df

        out = df.copy()

        for col, spec in self.columns_spec.items():
            typ = (spec.get("type") or "string").lower()

            # si la columna no existe, simplemente continúa (validación se hará luego)
            if col not in out.columns:
                continue

            if typ == "string":
                out[col] = out[col].astype("string")

            elif typ in ("int", "integer"):
                # quitar miles si aplica
                series = out[col]
                if self.thousands:
                    series = series.astype("string").str.replace(self.thousands, "", regex=False)
                # convertir
                out[col] = pd.to_numeric(series, errors="coerce").astype("Int64")

            elif typ in ("decimal", "float", "number"):
                series = out[col]
                # quitar miles
                if self.thousands:
                    series = series.astype("string").str.replace(self.thousands, "", regex=False)
                # normalizar decimal (si es diferente a '.')
                if self.decimal and self.decimal != ".":
                    series = series.astype("string").str.replace(self.decimal, ".", regex=False)
                out[col] = pd.to_numeric(series, errors="coerce")

            elif typ == "date":
                fmt = spec.get("format") or self.default_date_fmt
                out[col] = pd.to_datetime(out[col], format=fmt, errors="coerce").dt.normalize()

            elif typ == "timestamp":
                # intentar parseo flexible; si schema trae formato, úsalo
                fmt = spec.get("format")
                if fmt:
                    out[col] = pd.to_datetime(out[col], format=fmt, errors="coerce")
                else:
                    out[col] = pd.to_datetime(out[col], errors="coerce")

            else:
                # tipo desconocido -> lo dejamos como está pero avisamos 1 sola vez
                self.logger.debug(f"Tipo no reconocido en schema para '{col}': {typ}")

        return out

    # -------------------------------------------------------------------------
    # 3) Metadatos (md_user_load, md_origin)
    # -------------------------------------------------------------------------
    def _set_md_user_load(self, df: pd.DataFrame) -> None:
        if "md_user_load" not in self.columns_spec:
            return
        if "md_user_load" not in df.columns:
            # si no existe la columna, créala
            df["md_user_load"] = pd.NaT

        ts: Optional[pd.Timestamp] = None
        if self.md_user_load_from == "filename_date" and self.current_file:
            # buscar YYYY-MM-DD en el nombre del archivo
            m = re.search(r"\d{4}-\d{2}-\d{2}", os.path.basename(self.current_file))
            if m:
                try:
                    ts = pd.to_datetime(m.group(0), format="%Y-%m-%d", errors="coerce")
                except Exception:
                    ts = None

        if ts is None:
            # fallback: ctime del archivo
            if self.current_file and os.path.exists(self.current_file):
                ts = pd.to_datetime(datetime.fromtimestamp(os.path.getctime(self.current_file)))
            else:
                # último fallback: ahora
                ts = pd.Timestamp.utcnow()

        df["md_user_load"] = ts

    def _set_md_origin(self, df: pd.DataFrame) -> None:
        if "md_origin" not in self.columns_spec:
            return
        if "md_origin" not in df.columns:
            df["md_origin"] = pd.NA

        filename = os.path.basename(self.current_file) if self.current_file else ""
        path = os.path.abspath(self.current_file) if self.current_file else ""
        stem, suffix = os.path.splitext(filename)

        value = (
            self.md_origin_template
            .replace("{filename}", filename)
            .replace("{path}", path)
            .replace("{stem}", stem)
            .replace("{suffix}", suffix)
        )

        df["md_origin"] = value

    # -------------------------------------------------------------------------
    # 4) Hash (md_hash)
    # -------------------------------------------------------------------------
    def _compute_md_hash(self, df: pd.DataFrame) -> None:
        if not self.hash_cfg.enabled:
            return
        if "md_hash" not in self.columns_spec:
            # si el schema no define la columna, no calculamos
            return

        # Asegurarnos que la columna exista
        if "md_hash" not in df.columns:
            df["md_hash"] = pd.NA

        # Determinar columnas a incluir
        if self.hash_cfg.include:
            cols = list(self.hash_cfg.include)
        else:
            # todas menos md_* y business_key
            cols = [
                c for c in df.columns
                if not c.lower().startswith("md_") and c not in set(self.business_key or [])
            ]
            cols = sorted(cols)  # orden determinístico

        # excluir adicionales si pidieron
        if self.hash_cfg.exclude:
            cols = [c for c in cols if c not in set(self.hash_cfg.exclude)]

        hash_fn = _pick_hash_fn(self.hash_cfg.algorithm)

        def row_hash(row: pd.Series) -> str:
            parts = [
                _format_value_for_hash(
                    row.get(c, None),
                    null_token=self.hash_cfg.null_token,
                    date_format=self.hash_cfg.date_format,
                    case_mode=self.hash_cfg.case,
                )
                for c in cols
            ]
            payload = "|".join(parts).encode("utf-8")
            return hash_fn(payload).hexdigest()

        df["md_hash"] = df.apply(row_hash, axis=1)

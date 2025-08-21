from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Any, List, Tuple
from logging import Logger
from pathlib import Path
import pandas as pd
import numpy as np
import hashlib
from datetime import datetime, date
from src.data_loader.processing.schema import coerce_df_by_schema


def _safe_str(x) -> str:
    if x is None:
        return ""
    if isinstance(x, float) and np.isnan(x):
        return ""
    return str(x)


def _format_value_for_hash(val, null_token: str, date_format: str) -> str:
    # None/NaN/NaT
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return null_token
    if isinstance(val, pd._libs.tslibs.nattype.NaTType):
        return null_token

    # pandas.Timestamp / datetime / date
    if isinstance(val, pd.Timestamp):
        return val.strftime(date_format) if not pd.isna(val) else null_token
    if isinstance(val, (datetime, date)):
        return val.strftime(date_format)

    return _safe_str(val)


@dataclass
class HashConfig:
    enabled: bool = True
    include: List[str] = None
    exclude: List[str] = None
    algorithm: str = "sha256"
    null_token: str = "<NULL>"
    date_format: str = "%Y-%m-%d"
    case: str = "none"  # none|lower|upper


class Transformer:
    """
    Aplica transformaciones a un DataFrame que YA HA SIDO VALIDADO.
    - Aplica mapeo de columnas.
    - Realiza la conversión final de tipos de datos según el esquema.
    - Enriquece con metadatos: md_user_load, md_origin, md_hash.
    """
    def __init__(self, schema_cfg: Dict[str, Any], transform_cfg: Dict[str, Any], logger: Logger):
        # ... (El __init__ permanece casi igual, se puede quitar la coerción de fechas de aquí)
        self.schema_cfg = schema_cfg or {}
        self.transform_cfg = transform_cfg or {}
        self.logger = logger
        # ... (El resto de la configuración)
        self.mapping_mode: str = (schema_cfg.get("mapping_mode") or "lenient").lower()
        self.column_mapping: Dict[str, str] = schema_cfg.get("column_mapping") or {}
        self.md_user_load_from: str = (self.transform_cfg.get("md_user_load_from") or "file_ctime").lower()
        self.md_origin_tmpl: str = self.transform_cfg.get("md_origin_template") or "{filename}"
        self.business_key: List[str] = self.transform_cfg.get("business_key") or []
        hcfg = (self.transform_cfg.get("hash") or {})
        self.hash_cfg = HashConfig(
            enabled=bool(hcfg.get("enabled", True)),
            include=hcfg.get("include"),
            exclude=hcfg.get("exclude") or [],
            algorithm=hcfg.get("algorithm", "sha256"),
            null_token=hcfg.get("null_token", "<NULL>"),
            date_format=hcfg.get("date_format", "%Y-%m-%d"),
            case=hcfg.get("case", "none"),
        )


    # --- steps ---
    def _compute_md_user_load(self, df: pd.DataFrame, current_file: Path) -> None:
        if "md_user_load" not in df.columns:
            df["md_user_load"] = pd.NaT

        if self.md_user_load_from == "file_ctime":
            ts = pd.Timestamp.fromtimestamp(current_file.stat().st_ctime)
        elif self.md_user_load_from == "filename_date":
            # extrae primera fecha YYYY-MM-DD del nombre
            import re
            m = re.search(r"\d{4}-\d{2}-\d{2}", current_file.name)
            ts = pd.to_datetime(m.group(0)) if m else pd.Timestamp.utcnow()
        else:
            ts = pd.Timestamp.utcnow()

        df["md_user_load"] = ts
        self.logger.debug(f"md_user_load asignado: {ts.isoformat()}")

    def _compute_md_origin(self, df: pd.DataFrame, current_file: Path) -> None:
        if "md_origin" not in df.columns:
            df["md_origin"] = ""
        df["md_origin"] = self.md_origin_tmpl.format(filename=current_file.name, path=str(current_file))
        self.logger.debug(f"md_origin asignado con template '{self.md_origin_tmpl}'")


    def _compute_md_hash(self, df: pd.DataFrame) -> None:
        if not self.hash_cfg.enabled:
            return

        # Columnas base
        cols_schema = list((self.schema_cfg.get("columns", {}) or {}).keys())
        md_cols = [c for c in df.columns if c.lower().startswith("md_")]

        if self.hash_cfg.include:
            cols = list(self.hash_cfg.include)
        else:
            # todas del schema menos md_* y BK
            cols = [c for c in cols_schema if c not in md_cols and c not in self.business_key]

        cols = [c for c in cols if c in df.columns]  # existen en df
        cols_sorted = sorted(cols)

        algo = getattr(hashlib, self.hash_cfg.algorithm, hashlib.sha256)

        def row_hash(row: pd.Series) -> str:
            parts = []
            for c in cols_sorted:
                parts.append(
                    _format_value_for_hash(
                        row.get(c, None),
                        null_token=self.hash_cfg.null_token,
                        date_format=self.hash_cfg.date_format,
                    )
                )
            s = "|".join(parts)
            if self.hash_cfg.case == "lower":
                s = s.lower()
            elif self.hash_cfg.case == "upper":
                s = s.upper()
            return algo(s.encode("utf-8")).hexdigest()

        df["md_hash"] = df.apply(row_hash, axis=1)
        self.logger.debug(f"md_hash calculado sobre columnas: {cols_sorted}")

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

    # --- API ---
    def transform(self, df: pd.DataFrame, current_file: Path) -> pd.DataFrame:
        """
        Proceso principal de transformación sobre datos limpios.
        """
        if df is None or df.empty:
            self.logger.info("Transformer recibió un DataFrame vacío (ya validado).")
            return pd.DataFrame()

        # 1. Aplicar mapeo de columnas
        df_mapped = self._apply_column_mapping(df)

        # 2. Convertir tipos de datos al esquema final
        # Usamos la utilidad que ya tenías, que es perfecta para esto.
        df_typed = coerce_df_by_schema(
            df_mapped,
            self.schema_cfg,
            thousands=self.schema_cfg.get("thousands"),
            decimal=self.schema_cfg.get("decimal"),
        )
        self.logger.debug("Tipos de datos convertidos según el esquema.")

        # 3. Añadir metadatos
        self._compute_md_user_load(df_typed, current_file)
        self._compute_md_origin(df_typed, current_file)

        # 4. Calcular Hash
        self._compute_md_hash(df_typed)

        return df_typed

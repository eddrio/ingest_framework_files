# src/data_loader/processing/validator.py
from __future__ import annotations

from logging import Logger
import pandas as pd


class Validator:
    def __init__(self, schema_cfg: dict, logger: Logger):
        self.logger = logger
        cols = (schema_cfg.get("columns") or {})
        self.required = [c for c, spec in cols.items() if (spec or {}).get("required", False)]

    def split_good_bad(self, df: pd.DataFrame):
        # si faltan columnas requeridas, dejamos todo en bad con mensaje
        missing = [c for c in self.required if c not in df.columns]
        if missing:
            self.logger.error(f"Faltan columnas requeridas: {missing}")
            bad = df.copy()
            bad["_error"] = f"Missing required columns: {missing}"
            good = df.iloc[0:0].copy()
            return good, bad

        mask = df[self.required].notna().all(axis=1)
        good = df[mask].copy()
        bad = df[~mask].copy()
        if not bad.empty:
            bad["_error"] = "Nulls in required columns"
        return good, bad

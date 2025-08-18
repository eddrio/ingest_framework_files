
from __future__ import annotations
import pandas as pd
from typing import List, Tuple

class Validator:
    """Valida columnas requeridas; separa registros buenos/malos."""
    def __init__(self, required: List[str] | None = None):
        self.required = [c for c in (required or [])]

    def split_good_bad(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        if not self.required:
            return df, pd.DataFrame()
        mask = df[self.required].notna().all(axis=1)
        good = df[mask].copy()
        bad = df[~mask].copy()
        return good, bad

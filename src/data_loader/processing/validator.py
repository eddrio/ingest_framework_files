# src/data_loader/processing/validator.py
from __future__ import annotations
from typing import Dict, Any, Tuple
import pandas as pd
from logging import Logger


class Validator:
    """
    Valida un DataFrame crudo, permitiendo una estrategia flexible para errores
    de conversión de tipo basada en la directiva 'on_type_error' del schema.
    """

    def __init__(self, schema_cfg: Dict[str, Any], logger: Logger):
        self.schema_cfg = schema_cfg or {}
        self.columns_spec = self.schema_cfg.get("columns", {})
        self.logger = logger
        self.required_cols = [
            col for col, spec in self.columns_spec.items() if spec.get("required")
        ]

    def _generate_error_list(self, df: pd.DataFrame) -> pd.Series:
        """
        Orquesta todas las validaciones y genera una lista estructurada de errores.
        """
        all_errors = pd.Series([[] for _ in range(len(df))], index=df.index)

        # 1. Validar campos requeridos (siempre rechaza si son nulos)
        for col in self.required_cols:
            if col not in df.columns: continue
            mask = df[col].isnull() | (df[col].astype(str).str.strip() == "")
            if mask.any():
                error_detail = {
                    "column": col, "code": "REQUIRED_FIELD_NULL",
                    "message": f"El campo obligatorio '{col}' está nulo o vacío.",
                    "expected": "un valor no nulo",
                }
                for idx in df[mask].index:
                    all_errors.at[idx].append(dict(error_detail, value=df.at[idx, col]))

        # 2. Validar tipos de datos, respetando la directiva 'on_type_error'
        for col, spec in self.columns_spec.items():
            if col not in df.columns: continue

            # Determina la estrategia a seguir en caso de error de tipo
            on_error_strategy = spec.get("on_type_error", "reject").lower()

            # Si la estrategia es 'coerce_to_null', no tratamos el error de tipo como un fallo
            if on_error_strategy == "coerce_to_null":
                continue

            col_type = spec.get("type", "string").lower()
            series = df[col]
            not_null_mask = series.notna() & (series.astype(str).str.strip() != "")
            if not not_null_mask.any(): continue

            series_to_validate = series[not_null_mask]
            error_mask = pd.Series(False, index=series_to_validate.index)

            if col_type in ("int", "integer", "decimal", "number", "float"):
                error_mask = pd.to_numeric(series_to_validate, errors="coerce").isnull()
            elif col_type in ("date", "timestamp"):
                error_mask = pd.to_datetime(series_to_validate, errors="coerce").isnull()

            if error_mask.any():
                final_error_indices = series_to_validate[error_mask].index
                error_detail = {
                    "column": col, "code": "TYPE_CAST_ERROR",
                    "message": f"No se pudo convertir al tipo esperado '{col_type}'.",
                    "expected": col_type,
                }
                for idx in final_error_indices:
                    all_errors.at[idx].append(dict(error_detail, value=df.at[idx, col]))

        return all_errors

    def split_good_and_bad_rows(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
        # ... El resto del método split_good_and_bad_rows permanece exactamente igual ...
        if df.empty:
            return pd.DataFrame(), pd.DataFrame()

        missing_required = [c for c in self.required_cols if c not in df.columns]
        if missing_required:
            self.logger.error(f"Faltan columnas requeridas en el archivo: {missing_required}")
            bad_df = df.copy()
            bad_df["_validation_errors"] = [[{
                "column": None,
                "code": "MISSING_REQUIRED_COLUMNS",
                "message": f"Columnas requeridas faltantes en el archivo: {missing_required}",
                "value": None,
                "expected": ", ".join(missing_required),
            }]] * len(bad_df)
            return pd.DataFrame(columns=df.columns), bad_df

        error_lists = self._generate_error_list(df)
        has_errors_mask = error_lists.str.len() > 0

        bad_rows = df[has_errors_mask].copy()
        good_rows = df[~has_errors_mask].copy()

        if not bad_rows.empty:
            bad_rows["_validation_errors"] = error_lists[has_errors_mask]

        return good_rows, bad_rows
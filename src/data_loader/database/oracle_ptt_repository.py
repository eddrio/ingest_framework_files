from __future__ import annotations
import os
from logging import Logger
from datetime import datetime
from typing import Optional

import pandas as pd
import oracledb


class OraclePTTRepository:
    """Repositorio Oracle con Private Temporary Tables (PTT) via CTAS LIKE."""

    def __init__(self, logger: Logger):
        self.logger = logger
        self.user = os.getenv("DB_USER")
        self.password = os.getenv("DB_PASSWORD")
        self.dsn = os.getenv("DB_DSN")
        self.connection: Optional[oracledb.Connection] = None
        self._ptt_prefix = os.getenv("PRIVATE_TEMP_TABLE_PREFIX", "ORA$PTT_")
        if not all([self.user, self.password, self.dsn]):
            raise ValueError("Credenciales de la base de datos no encontradas en el entorno.")

    # Context manager
    def __enter__(self):
        self.connection = oracledb.connect(user=self.user, password=self.password, dsn=self.dsn)
        self.logger.info("✅ Conexión a la base de datos establecida.")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.connection:
            self.connection.close()
            self.logger.info("✅ Conexión a la base de datos cerrada.")

    # Helpers
    def _ptt_name(self, logical_staging: str) -> str:
        return f"{self._ptt_prefix}{logical_staging.upper()}"

    def _resolve_ptt(self, name: str) -> str:
        """Permite pasar nombre lógico ('STG_SALES') o PTT real ('ORA$PTT_STG_SALES')."""
        up = name.upper()
        return up if up.startswith(self._ptt_prefix) else self._ptt_name(up)

    def _ptt_exists(self, ptt_name: str) -> bool:
        sql = "SELECT COUNT(*) FROM user_private_temp_tables WHERE table_name = :tn"
        with self.connection.cursor() as cur:
            cur.execute(sql, tn=ptt_name.upper())
            (count,) = cur.fetchone()
            return count > 0

    def _normalize_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """Convierte NaN/<NA>/NaT -> None y Timestamps -> datetime para binds de oracledb."""
        out = df.copy()

        # Booleans a enteros opcionales (evita tipos no soportados)
        for c in out.columns:
            if pd.api.types.is_bool_dtype(out[c]):
                out[c] = out[c].astype("Int64")

        # A objeto y nulos a None
        out = out.astype("object").where(~pd.isna(out), None)

        # Pandas Timestamps -> datetime
        for c in out.columns:
            if out[c].dtype == "datetime64[ns]":
                out[c] = out[c].apply(lambda x: x.to_pydatetime() if isinstance(x, pd.Timestamp) else x)

        return out

    # Public API
    def ensure_private_temp_table_as(
        self, logical_staging: str, like_table: str, on_commit: str = "PRESERVE DEFINITION"
    ) -> str:
        ptt = self._ptt_name(logical_staging)
        if self._ptt_exists(ptt):
            with self.connection.cursor() as cur:
                cur.execute(f"TRUNCATE TABLE {ptt}")
            self.logger.debug("TRUNCATE aplicado a %s.", ptt)
            return ptt

        ddl = (
            f"CREATE PRIVATE TEMPORARY TABLE {ptt} "
            f"ON COMMIT {on_commit} AS SELECT * FROM {like_table} WHERE 1=0"
        )
        self.logger.info("Creando Private Temporary Table '%s' LIKE '%s'...", ptt, like_table)
        with self.connection.cursor() as cur:
            cur.execute(ddl)
        self.logger.info("PTT %s creada para esta sesión.", ptt)
        return ptt

    def bulk_insert_to_staging(self, df: pd.DataFrame, staging_table: str) -> None:
        """Inserta en bloque en la PTT. Acepta nombre lógico o PTT real."""
        if df is None or df.empty:
            self.logger.info("DataFrame vacío. Nada que insertar en %s.", staging_table)
            return

        ptt = self._resolve_ptt(staging_table)
        df = self._normalize_df(df)

        cols = list(df.columns)
        placeholders = ", ".join([f":{i + 1}" for i in range(len(cols))])
        sql = f"INSERT INTO {ptt} ({', '.join(cols)}) VALUES ({placeholders})"

        rows = list(df.itertuples(index=False, name=None))
        self.logger.info("Insertando en bloque %d filas en %s...", len(rows), ptt)

        assert self.connection is not None
        with self.connection.cursor() as cur:
            cur.executemany(sql, rows)

    def execute_merge_from_file(self, sql_path: str, logical_staging: str) -> None:
        ptt = self._ptt_name(logical_staging)
        self.logger.info("Leyendo script SQL desde: %s", sql_path)
        with open(sql_path, "r", encoding="utf-8") as f:
            sql_template = f.read()
        sql_script = sql_template.replace("{staging_table}", ptt).strip().rstrip(";").strip()

        assert self.connection is not None
        with self.connection.cursor() as cur:
            self.logger.info("Ejecutando MERGE usando staging %s...", ptt)
            cur.execute(sql_script)
            self.logger.info("MERGE ejecutado exitosamente. %s filas afectadas.", cur.rowcount)

    def commit(self) -> None:
        if self.connection:
            self.connection.commit()
            self.logger.info("Transacción confirmada.")

from __future__ import annotations
import os
from pathlib import Path
from typing import Dict, Any
import pandas as pd
import oracledb
from logging import Logger


class OraclePTTRepository:
    """Repositorio Oracle con Private Temporary Tables via CTAS LIKE."""
    def __init__(self, logger: Logger):
        self.logger = logger
        self.user = os.getenv("DB_USER")
        self.password = os.getenv("DB_PASSWORD")
        self.dsn = os.getenv("DB_DSN")
        self.connection = None
        self._ptt_prefix = os.getenv("PRIVATE_TEMP_TABLE_PREFIX", "ORA$PTT_")
        if not all([self.user, self.password, self.dsn]):
            raise ValueError("Credenciales de la base de datos no encontradas en el entorno.")

    def __enter__(self):
        self.connection = oracledb.connect(user=self.user, password=self.password, dsn=self.dsn)
        self.logger.info("✅ Conexión a la base de datos establecida.")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.connection:
            self.connection.close()
            self.logger.info("✅ Conexión a la base de datos cerrada.")

    # helpers
    def _ptt_name(self, logical_staging: str) -> str:
        return f"{self._ptt_prefix}{logical_staging.upper()}"

    def _ptt_exists(self, ptt_name: str) -> bool:
        sql = "SELECT COUNT(*) FROM user_private_temp_tables WHERE table_name = :tn"
        with self.connection.cursor() as cur:
            cur.execute(sql, tn=ptt_name.upper())
            (count,) = cur.fetchone()
            return count > 0

    # api
    def ensure_private_temp_table_as(self, logical_staging: str, like_table: str, on_commit: str = "PRESERVE DEFINITION") -> str:
        ptt = self._ptt_name(logical_staging)
        if self._ptt_exists(ptt):
            with self.connection.cursor() as cur:
                cur.execute(f"TRUNCATE TABLE {ptt}")
            self.logger.debug(f"TRUNCATE aplicado a {ptt}.")
            return ptt
        ddl = f"CREATE PRIVATE TEMPORARY TABLE {ptt} ON COMMIT {on_commit} AS SELECT * FROM {like_table} WHERE 1=0"
        self.logger.info(f"Creando Private Temporary Table '{ptt}' LIKE '{like_table}'...")
        with self.connection.cursor() as cur:
            cur.execute(ddl)
        self.logger.info(f"PTT {ptt} creada para esta sesión.")
        return ptt

    def _normalize_df_for_oracle(self, data_frame: pd.DataFrame) -> pd.DataFrame:
        """
        Normaliza un DataFrame para Oracle:
          - NaN/<NA>/NaT -> None
          - pd.Timestamp -> datetime (Python)
          - bool -> 0/1 (o None)
        """
        normalized_df = data_frame.copy()

        for column_name in normalized_df.columns:
            series = normalized_df[column_name]

            # Fechas/horas -> datetime | None
            if pd.api.types.is_datetime64_any_dtype(series) or series.dtype == "datetime64[ns, UTC]":
                series = pd.to_datetime(series, errors="coerce")
                normalized_df[column_name] = series.map(lambda v: v.to_pydatetime() if not pd.isna(v) else None)
                continue

            # Booleanos -> 0/1 | None
            if pd.api.types.is_bool_dtype(series):
                normalized_df[column_name] = series.astype("Int64").map(lambda v: None if pd.isna(v) else int(v))
                continue

            # Resto de tipos: fuerza object y sustituye nulos por None
            as_object = series.astype("object")
            normalized_df[column_name] = as_object.where(pd.notna(as_object), None)

        return normalized_df

    def bulk_insert_to_staging(self, data_frame: pd.DataFrame, staging_table: str) -> None:
        """
        Inserta en bloque en la tabla de staging.
        Supone que las columnas del DataFrame corresponden a las del staging.
        """
        normalized_df = self._normalize_df_for_oracle(data_frame)

        column_names = list(normalized_df.columns)
        bind_placeholders = ", ".join([f":{i + 1}" for i in range(len(column_names))])
        insert_sql = f"INSERT INTO {staging_table} ({', '.join(column_names)}) VALUES ({bind_placeholders})"

        rows_to_insert = list(normalized_df.itertuples(index=False, name=None))
        self.logger.info(f"Insertando en bloque {len(rows_to_insert)} filas en {staging_table}...")

        with self.connection.cursor() as cur:
            cur.executemany(insert_sql, rows_to_insert)

    def execute_merge_from_file(self, sql_path: str, logical_staging: str) -> None:
        ptt = self._ptt_name(logical_staging)
        self.logger.info(f"Leyendo script SQL desde: {sql_path}")
        with open(sql_path, "r", encoding="utf-8") as f:
            sql_template = f.read()
        sql_script = sql_template.replace("{staging_table}", ptt).strip().rstrip(";").strip()
        with self.connection.cursor() as cur:
            self.logger.info(f"Ejecutando MERGE usando staging {ptt}...")
            cur.execute(sql_script)
            self.logger.info(f"MERGE ejecutado. Filas afectadas: {cur.rowcount}")

    def commit(self) -> None:
        if self.connection:
            self.connection.commit()
            self.logger.info("Transacción confirmada.")

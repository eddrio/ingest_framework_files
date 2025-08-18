
from __future__ import annotations
import os
import pandas as pd
import oracledb
from logging import Logger

class OraclePTTRepository:
    """Repositorio Oracle con Private Temporary Tables (PTT) via CTAS LIKE."""
    def __init__(self, logger: Logger):
        self.logger = logger
        self.user = os.getenv("DB_USER")
        self.password = os.getenv("DB_PASSWORD")
        self.dsn = os.getenv("DB_DSN")
        self.connection = None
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

    def _ptt_exists(self, ptt_name: str) -> bool:
        sql = "SELECT COUNT(*) FROM user_private_temp_tables WHERE table_name = :tn"
        with self.connection.cursor() as cur:
            cur.execute(sql, tn=ptt_name.upper())
            (count,) = cur.fetchone()
            return count > 0

    def _normalize_df(self, df: pd.DataFrame) -> pd.DataFrame:
        df2 = df.copy()
        for c in df2.columns:
            if pd.api.types.is_bool_dtype(df2[c]):
                df2[c] = df2[c].astype("Int64")
        df2 = df2.astype("object").where(~pd.isna(df2), None)
        for c in df2.columns:
            df2[c] = df2[c].apply(lambda x: x.to_pydatetime() if isinstance(x, pd.Timestamp) else x)
        return df2

    # Public API
    def ensure_private_temp_table_as(self, logical_staging: str, like_table: str, on_commit: str = "PRESERVE DEFINITION") -> str:
        ptt = self._ptt_name(logical_staging)
        if self._ptt_exists(ptt):
            with self.connection.cursor() as cur:
                cur.execute(f"TRUNCATE TABLE {ptt}")
            self.logger.debug(f"TRUNCATE aplicado a {ptt}.")
            return ptt
        ddl = (
            f"CREATE PRIVATE TEMPORARY TABLE {ptt} "
            f"ON COMMIT {on_commit} AS SELECT * FROM {like_table} WHERE 1=0"
        )
        self.logger.info(f"Creando Private Temporary Table '{ptt}' LIKE '{like_table}'...")
        with self.connection.cursor() as cur:
            cur.execute(ddl)
        self.logger.info(f"PTT {ptt} creada para esta sesión.")
        return ptt

    def bulk_insert_to_staging(self, dataframe: pd.DataFrame, logical_staging: str) -> None:
        ptt = self._ptt_name(logical_staging)
        if not self._ptt_exists(ptt):
            raise RuntimeError(
                f"La PTT '{ptt}' no existe en la sesión. Llama a ensure_private_temp_table_as primero."
            )
        df_norm = self._normalize_df(dataframe)
        rows = [tuple(row) for row in df_norm.to_numpy()]
        cols = [f'"{col.upper()}"' for col in df_norm.columns]
        binds = ", ".join([f":{i+1}" for i in range(len(cols))])
        sql = f"INSERT INTO {ptt} ({', '.join(cols)}) VALUES ({binds})"
        self.logger.info(f"Insertando en bloque {len(rows)} filas en {ptt}...")
        with self.connection.cursor() as cur:
            cur.executemany(sql, rows)
        self.logger.debug("Inserción en bloque completada.")

    def execute_merge_from_file(self, sql_path: str, logical_staging: str) -> None:
        ptt = self._ptt_name(logical_staging)
        self.logger.info(f"Leyendo script SQL desde: {sql_path}")
        with open(sql_path, "r", encoding="utf-8") as f:
            sql_template = f.read()
        sql_script = sql_template.replace("{staging_table}", ptt).strip().rstrip(";").strip()
        with self.connection.cursor() as cur:
            self.logger.info(f"Ejecutando MERGE usando staging {ptt}...")
            cur.execute(sql_script)
            self.logger.info(f"MERGE ejecutado exitosamente. {cur.rowcount} filas afectadas.")

    def commit(self) -> None:
        if self.connection:
            self.connection.commit()
            self.logger.info("Transacción confirmada.")

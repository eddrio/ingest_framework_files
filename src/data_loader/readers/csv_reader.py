from __future__ import annotations
from typing import Iterator, Dict, Any, List
from pathlib import Path
import pandas as pd
from logging import Logger
from src.data_loader.ports.readers import BaseReader


def _schema_string_cols(schema_cfg: Dict[str, Any]) -> List[str]:
    cols = (schema_cfg or {}).get("columns", {})
    return [c for c, meta in cols.items() if str(meta.get("type", "")).lower() == "string"]


def _schema_date_cols(schema_cfg: Dict[str, Any]) -> List[str]:
    cols = (schema_cfg or {}).get("columns", {})
    return [c for c, meta in cols.items() if str(meta.get("type", "")).lower() in ("date", "timestamp")]


class CsvReader(BaseReader):
    """
    Reader CSV chunked. Respeta el schema:
      - string => dtype=str para preservar ceros a la izquierda
      - date/timestamp => parse_dates
    """
    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger: Logger, **options):
        super().__init__(path, schema_cfg, logger, **options)

        fs_opts = self.options.copy()
        self.sep = fs_opts.get("sep", ",")
        self.encoding = fs_opts.get("encoding", "utf-8")
        self.na_values = fs_opts.get("na_values", ["", "NULL", "Null", "NaN", "N/A", "None", "-"])
        self.decimal = fs_opts.get("decimal", ".")
        self.thousands = fs_opts.get("thousands")  # opcional
        self.chunk_size = fs_opts.get("chunk_size")  # puede ser None

        # Mapear tipos por schema
        self.string_cols = _schema_string_cols(schema_cfg)
        self.date_cols = _schema_date_cols(schema_cfg)

        # dtype garantiza texto literal en columnas string (evita perder ceros)
        self.dtype = {c: "string" for c in self.string_cols}

    def read(self) -> Iterator[pd.DataFrame]:
        self.logger.info(f"Fábrica de lectores: creando lector 'csv' para {self.path}")
        read_opts: Dict[str, Any] = dict(
            sep=self.sep,
            encoding=self.encoding,
            na_values=self.na_values,
            decimal=self.decimal,
            dtype=self.dtype or None,
        )
        if self.thousands:
            read_opts["thousands"] = self.thousands
        if self.chunk_size:
            read_opts["chunksize"] = self.chunk_size

        # Fechas: las convertiremos en Transformer con control de errores,
        # aquí sólo leemos crudo (ya que parse_dates con dtype=str puede chocar).
        # Si quisieras parsear aquí, quita esas columnas de dtype.
        try:
            if self.chunk_size:
                for chunk in pd.read_csv(self.path, **read_opts):
                    yield chunk
            else:
                df = pd.read_csv(self.path, **read_opts)
                yield df
        except Exception as e:
            self.logger.exception(f"Error leyendo CSV {self.path.name}")
            raise

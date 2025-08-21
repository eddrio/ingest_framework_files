# src/data_loader/readers/csv_reader.py
from __future__ import annotations
from typing import Iterator, Dict, Any
from pathlib import Path
import pandas as pd
from logging import Logger
from src.data_loader.ports.readers import BaseReader


class CsvReader(BaseReader):
    """
    Reader CSV chunked. Lee todas las columnas como texto (str) para
    preservar los datos originales y evitar la inferencia de tipos de pandas,
    lo que garantiza una validación posterior sin pérdida de información.
    """

    def __init__(self, path: Path, schema_cfg: Dict[str, Any], logger: Logger, **options):
        super().__init__(path, schema_cfg, logger, **options)
        fs_opts = self.options.copy()
        self.chunk_size = fs_opts.pop("chunksize", None)
        # El resto de las opciones se pasarán directamente a read_csv
        self.read_opts = fs_opts

    def read(self) -> Iterator[pd.DataFrame]:
        self.logger.info(f"Creando lector 'csv' para {self.path}. Todas las columnas se leerán como texto.")

        # Forzamos dtype=str para todas las columnas para evitar inferencia de tipos
        # y preservar datos originales para la validación.
        read_args = self.read_opts.copy()
        read_args["dtype"] = str

        # Si el usuario especificó chunksize, lo respetamos
        if self.chunk_size:
            read_args["chunksize"] = self.chunk_size

        try:
            reader = pd.read_csv(self.path, **read_args)
            if self.chunk_size:
                yield from reader
            else:
                yield reader
        except Exception as e:
            self.logger.exception(f"Error leyendo el CSV {self.path.name}")
            raise
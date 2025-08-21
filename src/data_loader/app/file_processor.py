# src/data_loader/app/file_processor.py
from __future__ import annotations
from typing import Iterator, Tuple, Callable
from pathlib import Path
import pandas as pd
from logging import Logger
from src.data_loader.ports.readers import BaseReader
from src.data_loader.processing.transformer import Transformer
from src.data_loader.processing.validator import Validator
from src.data_loader.sinks.dead_letter import DeadLetter


class FileProcessor:
    def __init__(self, job_cfg: dict, logger: Logger, reader_factory: Callable[[Path], BaseReader]):
        self.job_cfg = job_cfg or {}
        self.logger = logger
        self.reader_factory = reader_factory

        self.schema_cfg = (self.job_cfg.get("file_source", {}) or {}).get("schema", {}) or {}

        # Instanciar los componentes del pipeline
        self.validator = Validator(self.schema_cfg, logger)
        self.transformer = Transformer(
            self.schema_cfg, self.job_cfg.get("transform", {}), logger
        )
        self.dead_letter = DeadLetter(self.job_cfg, logger)

        self._current_file: Path | None = None

    def process_file(self, file_path: Path) -> Iterator[Tuple[pd.DataFrame, pd.DataFrame]]:
        """
        Lee un archivo en lotes y por cada lote, valida y separa los datos buenos
        de los malos, transformando solo los buenos.
        """
        self._current_file = file_path
        reader: BaseReader = self.reader_factory(self._current_file)

        for raw_batch_df in reader.read():
            # 1. Validar el lote crudo
            good_df_raw, bad_df = self.validator.split_good_and_bad_rows(raw_batch_df)

            # 2. Procesar y transformar solo los registros buenos
            transformed_df = self.transformer.transform(good_df_raw, self._current_file)

            # 3. Enviar registros malos al Dead Letter
            if not bad_df.empty:
                self.dead_letter.write(bad_df, self._current_file)

            yield transformed_df, bad_df
from __future__ import annotations
from typing import Dict, Any, Callable
from logging import Logger
import traceback
import pandas as pd
from src.data_loader.app.file_processor import FileProcessor
from src.data_loader.database.oracle_ptt_repository import OraclePTTRepository
from src.data_loader.tracker_factory import get_tracker
from src.data_loader.app.discovery import FileDiscoverer


class JobController:
    def __init__(self, job_cfg: Dict[str, Any], logger: Logger, reader_factory: Callable):
        self.job_cfg = job_cfg or {}
        self.logger = logger
        self.reader_factory = reader_factory
        self.tracker = get_tracker(self.job_cfg, logger)

        db_tgt = self.job_cfg.get("database_target", {}) or {}
        self.dest_table = db_tgt.get("destination_table")
        if not self.dest_table:
            raise ValueError("database_target.destination_table es obligatorio.")

        self.sql_path = self.job_cfg.get("sql_path")
        if not self.sql_path:
            raise ValueError("sql_path es obligatorio y debe apuntar al MERGE SQL.")

    def run(self) -> None:
        from src.data_loader.app.discovery import FileDiscoverer

        # Descubrir archivos
        discoverer = FileDiscoverer(self.job_cfg, self.logger)
        files = list(discoverer.iter_files())
        if not files:
            self.logger.info("No se encontraron archivos para procesar (discovery vacío).")
            return

        # Filtrar ya procesados (si el tracker almacena ruta completa, úsala)
        done = self.tracker.get_successfully_processed_files()
        files_to_process = [f for f in files if str(f) not in done and f.name not in done]
        if not files_to_process:
            self.logger.info("Todos los archivos ya fueron procesados previamente.")
            return

        # Procesador
        processor = FileProcessor(self.job_cfg, self.logger, reader_factory=self.reader_factory)

        with OraclePTTRepository(self.logger) as repo:
            staging_logical = f"STG_{self.dest_table}"
            staging_ptt = repo.ensure_private_temp_table_as(staging_logical, self.dest_table)

            for file_path in files_to_process:
                self.logger.info(f"Procesando archivo: {file_path.name}")
                total_rows_ok = 0
                total_rows_bad = 0
                try:
                    # El procesador ahora maneja el ciclo de lectura interno
                    for good_df, bad_df in processor.process_file(file_path):
                        total_rows_ok += len(good_df)
                        total_rows_bad += len(bad_df)

                        if not good_df.empty:
                            repo.bulk_insert_to_staging(good_df, staging_ptt)

                    # El MERGE y COMMIT se hacen una vez por archivo procesado
                    if total_rows_ok > 0:
                        repo.execute_merge_from_file(self.sql_path, staging_logical)
                        repo.commit()

                    self.tracker.log_file_processing(str(file_path), "SUCCESS", total_rows_ok, "")
                    self.logger.info(
                        f"Archivo {file_path.name} procesado. "
                        f"OK: {total_rows_ok}, Bad: {total_rows_bad}"
                    )
                except Exception as e:
                    self.tracker.log_file_processing(str(file_path), "FAILED", total_rows_ok, repr(e))
                    self.logger.error(f"Fallo crítico procesando {file_path.name}: {e}")
                    self.logger.debug(traceback.format_exc())
                    # Continúa con el siguiente archivo

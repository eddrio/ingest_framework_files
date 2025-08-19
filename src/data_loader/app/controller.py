
from __future__ import annotations
from pathlib import Path
import os
import pandas as pd
from logging import Logger
from .discovery import FileDiscoverer
from .file_processor import FileProcessor
from ..database.oracle_ptt_repository import OraclePTTRepository
from ..ports.tracking import StateTracker

class JobController:
    """Orquestación principal del job ETL."""
    def __init__(self, job_cfg: dict, tracker: StateTracker, logger: Logger, reader_factory):
        self.job_cfg = job_cfg
        self.tracker = tracker
        self.logger = logger
        self.reader_factory = reader_factory

    def run(self) -> None:
        fs_cfg = self.job_cfg.get("file_source", {})
        dlq_cfg = self.job_cfg.get("execution_control", {}).get("dead_letter_queue", {})
        dlq_path_tpl = dlq_cfg.get("path")

        discoverer = FileDiscoverer(fs_cfg.get("path_pattern"))
        processed = self.tracker.get_successfully_processed_files()
        processor = FileProcessor(self.job_cfg, self.logger, reader_factory=self.reader_factory)
        print("HARNES YOUR HOPES IN JUST ONE PERSON",discoverer)
        target_table = self.job_cfg.get("database_target", {}).get("destination_table", "SALES")

        with OraclePTTRepository(self.logger) as repo:
            print("Entro al ORACLEPPT ERPOSITORY")
            for file_path in discoverer.discover(processed):
                self.logger.info(f"Procesando archivo: {file_path}")
                total_good = 0
                total_bad = 0
                try:
                    staging_table = self._build_staging_table_name(file_path)

                    repo.ensure_private_temp_table_as(
                        logical_staging=staging_table,
                        like_table=target_table,
                        on_commit="PRESERVE DEFINITION",
                    )

                    for df in processor.read_batches(file_path):
                        good_df, bad_df = processor.transform(df)
                        if not bad_df.empty:
                            total_bad += len(bad_df)
                            self._write_dlq(bad_df, file_path, dlq_path_tpl)
                        if not good_df.empty:
                            total_good += len(good_df)
                            repo.bulk_insert_to_staging(good_df, staging_table)

                    sql_path = self.job_cfg.get("sql_path")
                    if sql_path:
                        repo.execute_merge_from_file(sql_path, staging_table)

                    repo.commit()
                    self.tracker.log_file_processing(str(file_path), "SUCCESS", total_good, "")
                    self.logger.info(
                        f"Archivo {os.path.basename(file_path)} procesado. OK: {total_good}, BAD: {total_bad}"
                    )
                except Exception as exc:
                    self.tracker.log_file_processing(str(file_path), "FAILED", total_good, str(exc))
                    self.logger.exception(f"Fallo procesando {file_path}:")

    def _build_staging_table_name(self, file_path: Path) -> str:
        dest = self.job_cfg.get("database_target", {}).get("destination_table", "TMP")
        return f"STG_{dest}"

    def _write_dlq(self, bad_df: pd.DataFrame, file_path: Path, template: str | None) -> None:
        if not template or bad_df.empty:
            return
        out = template.replace("{filename}", file_path.name)
        out_path = Path(out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        bad_df.to_csv(out_path, index=False)

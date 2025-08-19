from __future__ import annotations
import sys
from pathlib import Path
from dotenv import load_dotenv  # ← NUEVO

from src.data_loader.config_loader import load_job_config
from src.data_loader.utils.logger import setup_logger
from src.data_loader.tracker_factory import get_tracker
from src.data_loader.reader_factory import build_reader_factory
from src.data_loader.app.controller import JobController


def main() -> int:
    # Carga variables de entorno desde .env (si existe)
    # Busca el .env en el mismo directorio que main.py
    env_path = Path(__file__).resolve().parent / ".env"
    load_dotenv(dotenv_path=env_path)  # ← NUEVO

    if len(sys.argv) < 2:
        print("Uso: python main.py <ruta_config_yaml>")
        return 2

    config_path = Path(sys.argv[1])
    job_cfg = load_job_config(config_path)

    log_cfg = job_cfg.get("execution_control", {}).get("logging", {})
    logger = setup_logger(
        name="ETL_Framework",
        log_file=log_cfg.get("log_file", "logs/etl.log"),
        level=log_cfg.get("level", "INFO"),
    )

    tracker = get_tracker(job_cfg, logger)

    fs_cfg = job_cfg.get("file_source", {})
    schema_cfg = fs_cfg.get("schema", {}) or {}
    options = fs_cfg.get("options", {}) or {}
    file_type = fs_cfg.get("file_type")

    reader_factory = build_reader_factory(schema_cfg, logger, options, file_type)

    controller = JobController(job_cfg, tracker, logger, reader_factory=reader_factory)
    controller.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


from __future__ import annotations
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LEVELS = {
    "CRITICAL": logging.CRITICAL,
    "ERROR": logging.ERROR,
    "WARNING": logging.WARNING,
    "INFO": logging.INFO,
    "DEBUG": logging.DEBUG,
}

def setup_logger(name: str, log_file: str, level: str = "INFO") -> logging.Logger:
    log_level = LEVELS.get(level.upper(), logging.INFO)
    logger = logging.getLogger(name)
    logger.setLevel(log_level)
    logger.handlers.clear()

    Path(log_file).parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

    fh = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3)
    fh.setFormatter(fmt)
    fh.setLevel(log_level)
    logger.addHandler(fh)

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    sh.setLevel(log_level)
    logger.addHandler(sh)

    return logger

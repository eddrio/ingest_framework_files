from __future__ import annotations
from abc import ABC, abstractmethod
from typing import Set
from logging import Logger

class BaseStateTracker(ABC):
    """Interfaz para estrategia de seguimiento de archivos procesados."""
    def __init__(self, config: dict, logger: Logger):
        self.config = config or {}
        self.logger = logger

    @abstractmethod
    def get_successfully_processed_files(self) -> Set[str]:
        """Devuelve claves de archivos procesados con éxito (ruta completa o basename)."""
        ...

    @abstractmethod
    def log_file_processing(self, file_path: str, status: str, row_count: int, message: str):
        """Registra el resultado del procesamiento de un archivo."""
        ...

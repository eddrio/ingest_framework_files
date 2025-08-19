
from __future__ import annotations
from pathlib import Path
from typing import Iterable, Iterator, Set
import glob

class FileDiscoverer:
    """Descubre archivos a procesar respetando un patrón y evitando repetidos."""
    def __init__(self, path_pattern: str | list[str]):
        self.path_pattern = path_pattern

    def discover(self, already_processed: Iterable[str] | None = None) -> Iterator[Path]:
        processed: Set[str] = set(already_processed or [])
        for pattern in self._patterns():
            for p in sorted(glob.glob(pattern)):
                print("Archivo: ", p)
                if p not in processed:
                    yield Path(p)

    def _patterns(self) -> list[str]:
        if isinstance(self.path_pattern, str):
            return [self.path_pattern]
        return list(self.path_pattern or [])


from __future__ import annotations
from pathlib import Path
import yaml

def load_job_config(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"No existe el archivo de configuración: {path}")
    with path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    return cfg

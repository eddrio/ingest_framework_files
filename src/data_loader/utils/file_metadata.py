# src/data_loader/utils/file_metadata.py
from __future__ import annotations
from datetime import datetime
from pathlib import Path
import re

# Patrones comunes: 2025-08-11, 2025_08_11, 11-08-2025, 11_08_2025
_DATE_PATTERNS = [
    r'(?P<y>\d{4})[-_](?P<m>\d{2})[-_](?P<d>\d{2})',
    r'(?P<d>\d{2})[-_](?P<m>\d{2})[-_](?P<y>\d{4})',
]

def infer_file_datetime(path: Path) -> datetime:
    """
    1) Intenta inferir fecha desde el nombre del archivo.
    2) Luego birth time (si está disponible).
    3) Finalmente mtime.
    Devuelve un datetime naive (hora 00:00:00 si viene del nombre).
    """
    name = path.name

    # 1) nombre de archivo
    for pat in _DATE_PATTERNS:
        m = re.search(pat, name)
        if m:
            y = int(m.group('y'))
            mth = int(m.group('m'))
            d = int(m.group('d'))
            return datetime(y, mth, d, 0, 0, 0)

    # 2) birth time (macOS, algunos FS)
    st = path.stat()
    ts = getattr(st, "st_birthtime", None)
    if ts:
        return datetime.fromtimestamp(ts)

    # 3) mtime (siempre disponible)
    return datetime.fromtimestamp(st.st_mtime)

# src/data_loader/sinks/dead_letter.py
from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Dict, Any
import pandas as pd
from datetime import datetime, date
from logging import Logger


class DeadLetter:
    """
    Gestiona el almacenamiento de registros que fallaron durante la validación.
    Escribe todos los errores de una ejecución de job en un único archivo
    JSON Lines (.jsonl) para un análisis centralizado y estructurado.
    """

    def __init__(self, config: Dict, logger: Logger):
        dl_config = (config.get("execution_control", {}) or {}).get("dead_letter", {})
        path_template = dl_config.get("path")
        self.logger = logger
        self.output_path = None

        if path_template:
            # Genera un timestamp para el nombre del archivo de esta ejecución
            run_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

            # Reemplaza placeholders. Damos prioridad a un timestamp para unicidad.
            # Los placeholders de archivo individual como {filename} ya no aplican.
            if "{filename}" in path_template or "{basename}" in path_template:
                self.logger.warning(
                    "Los placeholders {filename} o {basename} no se recomiendan para un "
                    "dead letter consolidado. Se generará un nombre de archivo único por ejecución."
                )
                # Eliminamos los placeholders para evitar errores
                path_template = path_template.replace("{filename}", "").replace("{basename}", "")

            # Formatea la ruta final del archivo de log de errores
            self.output_path = path_template.format(timestamp=run_timestamp)

            # Asegura que la extensión sea .jsonl
            if not self.output_path.lower().endswith('.jsonl'):
                self.output_path = str(Path(self.output_path).with_suffix('.jsonl'))

            base_dir = Path(self.output_path).parent
            os.makedirs(base_dir, exist_ok=True)
            self.logger.info(f"Dead Letter (JSONL) consolidado para esta ejecución: '{self.output_path}'")
        else:
            self.logger.warning(
                "La ruta para 'dead_letter' no está configurada. "
                "Los registros erróneos no se guardarán."
            )

    def _to_serializable(self, obj):
        """Convierte tipos no serializables por defecto en JSON."""
        if isinstance(obj, (datetime, date)):
            return obj.isoformat()
        return str(obj)

    def write(self, bad_rows_df: pd.DataFrame, source_file: Path):
        """
        Añade registros erróneos al archivo .jsonl consolidado del job.
        """
        if not self.output_path or bad_rows_df.empty:
            return

        try:
            # El archivo se abre en modo 'append' para añadir errores de diferentes archivos
            with open(self.output_path, "a", encoding="utf-8") as f:
                for index, row in bad_rows_df.iterrows():
                    original_record = row.drop("_validation_errors").to_dict()
                    original_record_json = {
                        k: v if pd.notna(v) else None for k, v in original_record.items()
                    }
                    json_record = {
                        "source_file_name": source_file.name,
                        "line_number": int(index) + 2,
                        "original_record_json": original_record_json,
                        "errors": row["_validation_errors"],
                        "failed_at_utc": datetime.utcnow().isoformat(),
                        "processing_date": date.today().isoformat(),
                    }
                    f.write(json.dumps(json_record, default=self._to_serializable) + "\n")

            self.logger.warning(
                f"Se han enviado {len(bad_rows_df)} registros de '{source_file.name}' al Dead Letter."
            )
        except Exception as e:
            self.logger.exception(
                f"No se pudo escribir en el archivo Dead Letter '{self.output_path}'. Error: {e}"
            )
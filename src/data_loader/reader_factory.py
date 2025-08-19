# src/data_loader/reader_factory.py (fragmento)
def build_reader_factory(schema_cfg, logger, options, file_type: str | None = None):
    from pathlib import Path
    from src.data_loader.readers.csv_reader import CsvReader
    from src.data_loader.readers.excel_reader import ExcelReader
    from src.data_loader.readers.parquet_reader import ParquetReader
    from src.data_loader.ports.readers import BaseReader

    def factory(path: Path) -> BaseReader:
        kind = (file_type or "").strip().lower()
        if not kind:
            sfx = path.suffix.lower()
            if sfx in (".csv", ".txt"):
                kind = "csv"
            elif sfx in (".xlsx", ".xls", ".xlsm", ".xlsb"):
                kind = "excel"
            elif sfx in (".parquet", ".pq"):
                kind = "parquet"
            else:
                raise ValueError(f"Formato de archivo no soportado: {sfx}")

        if kind == "csv":
            return CsvReader(path, schema_cfg, logger, options=options)
        if kind == "excel":
            return ExcelReader(path, schema_cfg, logger, options=options)
        if kind == "parquet":
            return ParquetReader(path, schema_cfg, logger, options=options)
        raise ValueError(f"Tipo de archivo no soportado: {kind}")

    return factory

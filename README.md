
# ETL Oracle con PTT, SOLID y soporte CSV/XLSX/XLSB/Parquet

## Requisitos
- Python 3.10+
- Librerías en `requirements.txt`
- Acceso Oracle (thin) con `oracledb`

## Setup
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
mkdir -p data/inbox data/state logs
```

## Ejecutar
```bash
python main.py config/jobs/process_sales_data.yaml
```

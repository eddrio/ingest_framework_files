from pathlib import Path
from datetime import date, timedelta
import random
import pandas as pd

CITIES = [
    "Madrid", "Barcelona", "Sevilla", "Valencia", "Bilbao",
    "Lisboa", "Oporto", "París", "Roma", "Berlín"
]
FIRST_NAMES = ["Ana", "Luis", "María", "Juan", "Lucía", "Carlos", "Elena", "Pedro", "Sofía", "Diego"]
LAST_NAMES = ["García", "Fernández", "López", "Martínez", "Sánchez", "Pérez", "Gómez", "Díaz", "Hernández", "Ruiz"]

def rand_date(start: date, end: date) -> date:
    days = (end - start).days
    return start + timedelta(days=random.randint(0, days))

def make_policy_number() -> str:
    # Formato requerido: 01.{10 dígitos}
    return "01." + "".join(random.choice("0123456789") for _ in range(10))

def make_phone() -> str:
    # Ejemplo simple: 09 + 8 dígitos
    return "09" + "".join(random.choice("0123456789") for _ in range(8))

def make_rows(n: int):
    rows = []
    for _ in range(n):
        fn = random.choice(FIRST_NAMES)
        ln = random.choice(LAST_NAMES)
        pob = random.choice(CITIES)
        dob = rand_date(date(1970, 1, 1), date(2004, 12, 31))
        start = rand_date(date(2023, 1, 1), date(2025, 12, 31))
        end = start + timedelta(days=random.randint(30, 365))
        amount = round(random.uniform(500.0, 50000.0), 2)

        rows.append({
            "policy_number": make_policy_number(),
            "first_name": fn,
            "last_name": ln,
            "place_of_birth": pob,
            "phone_number": make_phone(),
            "date_of_birth": dob,          # se guarda como fecha nativa
            "policy_amount": amount,
            "policy_start": start,
            "policy_end": end,
        })
    return rows

def write_book(count: int, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(make_rows(count))
    path = out_dir / f"clients_{count}.xlsx"
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="Clientes", index=False)
    print(f"✅ creado: {path}")

if __name__ == "__main__":
    # Carpeta de salida = la misma donde vive este script
    out_dir = Path(__file__).resolve().parent
    for c in (10, 20, 30, 40):
        write_book(c, out_dir)


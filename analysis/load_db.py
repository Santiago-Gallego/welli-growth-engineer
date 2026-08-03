"""
Carga data/script.sql (escrito para Postgres) en un SQLite local para el EDA.
SQLite es dynamically-typed asi que ignora los tipos (UUID, NUMERIC(12,0), CHECK)
sin problema - no hace falta reescribir el DDL.

Uso:
    python load_db.py            # crea welli.db en analysis/
"""
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent
SQL_PATH = ROOT.parent / "data" / "script.sql"
DB_PATH = ROOT / "welli.db"


def to_sqlite_sql(raw_sql: str) -> str:
    # sqlite3 no entiende `DATE '2026-01-01'` (literal tipado de Postgres) -> lo dejamos como string
    raw_sql = re.sub(r"\bDATE\s+'([^']*)'", r"'\1'", raw_sql)
    raw_sql = re.sub(r"\bTIMESTAMP\s+'([^']*)'", r"'\1'", raw_sql)
    return raw_sql


def main():
    raw_sql = SQL_PATH.read_text(encoding="utf-8")
    sql = to_sqlite_sql(raw_sql)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(sql)
    conn.commit()

    for table in ("aliados_medicos", "pacientes", "creditos"):
        n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"{table}: {n} filas")

    conn.close()
    print(f"\nDB lista en {DB_PATH}")


if __name__ == "__main__":
    main()

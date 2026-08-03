"""
EDA · Welli Growth Engineer
===========================
Corre sobre welli.db (generado por load_db.py).

Objetivo: entender que atributos DISPONIBLES AL MOMENTO DEL LEAD (especialidad,
ciudad, num_sedes, antiguedad) predicen buen desempeno posterior. NUNCA usamos
variables de desempeno (dias_mora, volumen de creditos, tasa_conversion) para
puntuar a un lead nuevo -- esas no existen todavia cuando el lead entra. Se usan
aqui solo para DEFINIR el ICP sobre aliados ya activos.

Salida: analysis/aliados_enriquecido.csv (una fila por aliado con metricas
derivadas) + prints con los hallazgos.

Uso:
    python load_db.py
    python eda.py
"""
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

DB_PATH = Path(__file__).parent / "welli.db"
OUT_CSV = Path(__file__).parent / "aliados_enriquecido.csv"

pd.set_option("display.width", 120)
pd.set_option("display.max_columns", 20)


def load():
    conn = sqlite3.connect(DB_PATH)
    aliados = pd.read_sql("SELECT * FROM aliados_medicos", conn, parse_dates=["fecha_afiliacion"])
    creditos = pd.read_sql(
        "SELECT * FROM creditos", conn, parse_dates=["fecha_solicitud", "fecha_desembolso"]
    )
    conn.close()
    return aliados, creditos


# Estados de creditos que cuentan como "originacion sana" vs "mora"
ESTADOS_DESEMBOLSADOS = {"desembolsado", "al_dia", "en_mora"}  # ya paso por el dinero fluyo
ESTADOS_APROBADOS = {"aprobado", "firma_contrato", "desembolsado", "al_dia", "en_mora"}
ESTADOS_RECHAZADOS = {"rechazado"}
# "Hoy" para calcular antiguedad: usamos la fecha mas reciente que aparece en la data
# (no Date.now(), para que el analisis sea reproducible con este dataset fijo)


def derive_metrics(aliados: pd.DataFrame, creditos: pd.DataFrame) -> pd.DataFrame:
    hoy = creditos["fecha_solicitud"].max()

    g = creditos.groupby("aliado_id")

    agg = g["id"].count().rename("creditos_solicitados").to_frame()
    agg["creditos_aprobados"] = g.apply(
        lambda d: d["estado"].isin(ESTADOS_APROBADOS).sum(), include_groups=False
    )
    agg["creditos_rechazados"] = g.apply(
        lambda d: d["estado"].isin(ESTADOS_RECHAZADOS).sum(), include_groups=False
    )
    agg["creditos_desembolsados"] = g.apply(
        lambda d: d["estado"].isin(ESTADOS_DESEMBOLSADOS).sum(), include_groups=False
    )
    agg["creditos_en_mora"] = g.apply(
        lambda d: (d["estado"] == "en_mora").sum(), include_groups=False
    )
    agg["creditos_al_dia"] = g.apply(
        lambda d: (d["estado"] == "al_dia").sum(), include_groups=False
    )
    agg["monto_promedio"] = g["monto"].mean()
    agg["monto_total_desembolsado"] = g.apply(
        lambda d: d.loc[d["estado"].isin(ESTADOS_DESEMBOLSADOS), "monto"].sum(),
        include_groups=False,
    )

    df = aliados.set_index("id").join(agg, how="left")

    for c in [
        "creditos_solicitados",
        "creditos_aprobados",
        "creditos_rechazados",
        "creditos_desembolsados",
        "creditos_en_mora",
        "creditos_al_dia",
        "monto_total_desembolsado",
    ]:
        df[c] = df[c].fillna(0)

    # Formula de conversion dada por el enunciado
    df["tasa_conversion"] = np.where(
        df["creditos_solicitados"] > 0,
        df["creditos_desembolsados"] / df["creditos_solicitados"],
        0.0,
    )

    # Tasa de mora: de lo que SI se desembolso, cuanto termino en mora
    # (denominador = desembolsados; un aliado sin desembolsos no tiene mora que juzgar)
    denom_mora = df["creditos_al_dia"] + df["creditos_en_mora"]
    df["tasa_mora"] = np.where(denom_mora > 0, df["creditos_en_mora"] / denom_mora, np.nan)

    df["antiguedad_meses"] = ((hoy - df["fecha_afiliacion"]).dt.days / 30.44).round(1)

    # "Originaciones sanas" = desembolsado y no en mora (proxy simple del partner LTV)
    df["originaciones_sanas"] = df["creditos_desembolsados"] - df["creditos_en_mora"]

    df["tamano"] = pd.cut(
        df["num_sedes"], bins=[0, 1, 2, 4, np.inf], labels=["1 sede", "2 sedes", "3-4 sedes", "5+ sedes"]
    )

    return df.reset_index()


def definir_buen_aliado(df: pd.DataFrame) -> pd.DataFrame:
    """
    Definicion de 'buen aliado' para este ejercicio (documentada en el resumen):
    activo, con volumen minimo (evita ruido de 1 credito suerte) Y tasa_mora baja.
    Esto es evaluacion de DESEMPENO -- solo se usa para etiquetar a los aliados
    activos y aprender el patron. Un lead nuevo NUNCA tiene estas columnas.
    """
    con_volumen = df["creditos_solicitados"] >= 3
    buena_conversion = df["tasa_conversion"] >= df.loc[con_volumen, "tasa_conversion"].median()
    baja_mora = df["tasa_mora"].fillna(0) <= 0.15
    df["buen_aliado"] = (con_volumen & buena_conversion & baja_mora).astype(int)
    return df


def fmt_pct(seg: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Formatea columnas de fraccion (0-1) como string de porcentaje ('73.3%')
    para impresion. La correlacion de Pearson NO pasa por aca -- esa se
    imprime como decimal (-1 a 1), que es su convencion correcta."""
    out = seg.copy()
    for c in cols:
        out[c] = (out[c] * 100).round(1).astype(str) + "%"
    return out



def print_findings(df: pd.DataFrame):
    print("=" * 70)
    print("EDA · Welli · aliados medicos")
    print("=" * 70)


    activos = df[df["estado"] == "activo"]
    print(f"\nTotal aliados: {len(df)} | activos: {len(activos)} | con creditos: {(df['creditos_solicitados']>0).sum()}")
    print(f"Buenos aliados (definicion aplicada): {df['buen_aliado'].sum()} ({df['buen_aliado'].mean():.1%})")

    print("\n--- Tasa de conversion y mora por especialidad (aliados con >=3 solicitudes) ---")
    base = df[df["creditos_solicitados"] >= 3]
    seg = base.groupby("especialidad").agg(
        n=("id", "count"),
        tasa_conversion=("tasa_conversion", "mean"),
        tasa_mora=("tasa_mora", "mean"),
        pct_buen_aliado=("buen_aliado", "mean"),
    ).sort_values("pct_buen_aliado", ascending=False)
    print(fmt_pct(seg, ["tasa_conversion", "tasa_mora", "pct_buen_aliado"]))

    print("\n--- Por numero de sedes ---")
    seg2 = base.groupby("tamano", observed=True).agg(
        n=("id", "count"),
        tasa_conversion=("tasa_conversion", "mean"),
        tasa_mora=("tasa_mora", "mean"),
        pct_buen_aliado=("buen_aliado", "mean"),
    )
    print(fmt_pct(seg2, ["tasa_conversion", "tasa_mora", "pct_buen_aliado"]))

    print("\n--- Por ciudad (top 8 por volumen) ---")
    top_ciudades = base["ciudad"].value_counts().head(8).index
    seg3 = base[base["ciudad"].isin(top_ciudades)].groupby("ciudad").agg(
        n=("id", "count"),
        tasa_conversion=("tasa_conversion", "mean"),
        tasa_mora=("tasa_mora", "mean"),
        pct_buen_aliado=("buen_aliado", "mean"),
    ).sort_values("pct_buen_aliado", ascending=False)
    print(fmt_pct(seg3, ["tasa_conversion", "tasa_mora", "pct_buen_aliado"]))

    print("\n--- Antiguedad vs desempeno (cuartiles) ---")
    base = base.copy()
    base["antiguedad"] = pd.qcut(base["antiguedad_meses"], 4, duplicates="drop")
    seg4 = base.groupby("antiguedad", observed=True).agg(
        n=("id", "count"),
        tasa_conversion=("tasa_conversion", "mean"),
        pct_buen_aliado=("buen_aliado", "mean"),
    )
    print(fmt_pct(seg4, ["tasa_conversion", "pct_buen_aliado"]))

    print("\n--- Correlacion simple de num_sedes / antiguedad con tasa_conversion ---")
    print("(coeficiente de Pearson, va de -1 a 1 -- no es un porcentaje)")
    print(base[["num_sedes", "antiguedad_meses", "tasa_conversion"]].corr(numeric_only=True)["tasa_conversion"].round(3))


def main():
    aliados, creditos = load()
    df = derive_metrics(aliados, creditos)
    df = definir_buen_aliado(df)
    print_findings(df)
    df.to_csv(OUT_CSV, index=False)
    print(f"\nCSV enriquecido guardado en {OUT_CSV}")


if __name__ == "__main__":
    main()

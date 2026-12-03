import pandas as pd
from src.data.dolt_source import DoltOptionsProcessor

RAW_CSV = "data/raw/spy_options.csv"
PARQUET_PATH = "data/processed/spx_options_master.parquet"

VENTANAS = {
    "Agosto 2024": ("2024-07-25", "2024-08-20"),
    "Verano 2026": ("2026-05-01", "2026-08-15"),
}

print("1. Escaneando ventanas en el CSV crudo...")
muestras_csv = {k: [] for k in VENTANAS}

for chunk in pd.read_csv(RAW_CSV, chunksize=250_000, low_memory=False):
    chunk["date"] = pd.to_datetime(chunk["date"])
    for nombre, (ini, fin) in VENTANAS.items():
        mask = (chunk["date"] >= ini) & (chunk["date"] <= fin)
        if mask.any():
            muestras_csv[nombre].append(chunk.loc[mask])

print("2. Ejecutando DoltOptionsProcessor...")
df_opt = DoltOptionsProcessor(RAW_CSV).fetch_data()
df_opt.index = pd.to_datetime(df_opt.index)
df_opt = df_opt.sort_index()

df_master = pd.read_parquet(PARQUET_PATH)
df_master.index = pd.to_datetime(df_master.index)

for nombre, (ini, fin) in VENTANAS.items():
    print(f"\n{'=' * 72}")
    print(f" DIAGNÓSTICO: {nombre} ({ini} a {fin})")
    print(f"{'=' * 72}")

    # A. CSV Crudo
    if muestras_csv[nombre]:
        df_raw = pd.concat(muestras_csv[nombre], ignore_index=True)
        fechas_raw = sorted(df_raw["date"].dt.date.unique())
        print(f"\n[A] CSV CRUDO: {len(fechas_raw)} fechas únicas | {len(df_raw)} filas")
        print(f"    Fechas ({fechas_raw[0]} .. {fechas_raw[-1]}):")
        print("   ", [str(d) for d in fechas_raw])

        # Revisar calidad de columnas clave
        cols_objetivo = {"delta", "gamma", "vega", "theta", "vol", "iv", "implied_volatility", "bid", "ask"}
        cols_presentes = [c for c in df_raw.columns if c.lower() in cols_objetivo]
        if cols_presentes:
            filas_resumen = []
            for c in cols_presentes:
                serie_num = pd.to_numeric(df_raw[c], errors="coerce")
                filas_resumen.append({
                    "Columna": c,
                    "NaN (%)": round(serie_num.isna().mean() * 100, 2),
                    "Ceros (%)": round((serie_num == 0).mean() * 100, 2),
                    "Min": serie_num.min(),
                    "Max": serie_num.max(),
                })
            print("\n    Calidad de columnas en CSV crudo:")
            print(pd.DataFrame(filas_resumen).to_string(index=False))
    else:
        print("\n[A] CSV CRUDO: 0 filas encontradas en esta ventana (apagón en origen).")

    # B. Salida directa de DoltOptionsProcessor
    opt_win = df_opt.loc[ini:fin]
    print(f"\n[B] TRAS DoltOptionsProcessor: {len(opt_win)} fechas")
    if not opt_win.empty:
        nulos_col = opt_win.isna().sum()
        nulos_col = nulos_col[nulos_col > 0]
        if not nulos_col.empty:
            print("    Columnas con NaN en df_opt:")
            print(nulos_col.to_string())
        else:
            print("    Ninguna columna con NaN en las fechas que sobrevivieron.")

        diffs_opt = opt_win.index.to_series().diff().dt.days
        saltos_opt = diffs_opt[diffs_opt > 4]
        if not saltos_opt.empty:
            print("    Saltos > 4 días ya presentes en df_opt:")
            for fecha, dias in saltos_opt.items():
                print(f"      Hasta {fecha.date()} -> {int(dias)} días")

    # C. Parquet maestro final
    master_win = df_master.loc[ini:fin]
    print(f"\n[C] PARQUET FINAL: {len(master_win)} fechas")
    diffs_m = master_win.index.to_series().diff().dt.days
    for fecha, dias in diffs_m[diffs_m > 4].items():
        print(f"    Salto en Parquet hasta {fecha.date()} -> {int(dias)} días")
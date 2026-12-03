import pandas as pd

# 1. Revisar el dataset maestro (.parquet)
df = pd.read_parquet("data/processed/spx_options_master.parquet").sort_index()
df.index = pd.to_datetime(df.index)

print("=== SESIONES POR AÑO EN PARQUET MAESTRO ===")
print(df.index.year.value_counts().sort_index())

gaps = df.index.to_series().diff().dt.days
print("\n=== ESTADÍSTICAS DE HUECOS (días naturales entre filas) ===")
print(gaps.describe())
print(f"Huecos mayores de 5 días naturales: {(gaps > 5).sum()}")
print("\nLos 10 huecos más grandes:")
top_gaps = gaps.nlargest(10)
for fecha, dias in top_gaps.items():
    print(f"  Hasta {fecha.date()} -> salto de {int(dias)} días")

# 2. Comprobar cuántas fechas únicas trae el CSV crudo de DoltHub
cols = pd.read_csv("data/raw/spy_options.csv", nrows=0).columns.tolist()
date_col = next((c for c in cols if "date" in c.lower()), cols[0])
raw_dates = pd.read_csv("data/raw/spy_options.csv", usecols=[date_col])[date_col]
raw_dates = pd.to_datetime(raw_dates).drop_duplicates().sort_values()

print(f"\n=== FECHAS ÚNICAS POR AÑO EN CSV CRUDO (columna '{date_col}') ===")
print(raw_dates.dt.year.value_counts().sort_index())
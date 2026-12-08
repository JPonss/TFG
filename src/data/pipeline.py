import numpy as np
import pandas as pd
from src.data.dolt_source import DoltOptionsProcessor
from src.data.yfinance_source import YahooIndexProvider
from src.data.fred_source import FredIndexProvider


class DataPipeline:
    def __init__(self, options_csv: str, output_path: str):
        self.options_processor = DoltOptionsProcessor(options_csv)
        self.fred_provider = FredIndexProvider()
        self.output_path = output_path

    def run(self) -> pd.DataFrame:
        print("1. Procesando cadena de opciones de DoltHub...")
        df_options = self.options_processor.fetch_data()
        df_options.index = pd.to_datetime(df_options.index).tz_localize(None).normalize()
        df_options = df_options.sort_index()

        # Inicio continuo real (descarta la fila suelta de 2019) y fin hasta el último dato de opciones
        start_cutoff = max(pd.Timestamp("2020-01-06"), df_options.index.min())
        end_cutoff = df_options.index.max()

        # Margen de 90 días previos para calentar SMA50 y HV_20D
        start_date_str = (start_cutoff - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
        end_date_str = (end_cutoff + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

        print("2. Descargando SPX y VIX desde Yahoo Finance y parcheando huecos con FRED...")
        df_yf = YahooIndexProvider(start_date=start_date_str, end_date=end_date_str).fetch_data()
        df_yf.index = pd.to_datetime(df_yf.index).tz_localize(None).normalize()
        df_yf = df_yf.sort_index()

        df_fred = self.fred_provider.fetch_data(start_date=start_date_str, end_date=end_date_str)

        # Unificar cierres brutos: Yahoo como base + FRED para rellenar cualquier fecha faltante (p. ej. verano 2026)
        spx_close = df_yf["SPX_Close"].combine_first(df_fred["SPX_Close"]).sort_index()
        vix_close = df_yf["VIX_Close"].combine_first(df_fred["VIX_Close"]).sort_index()

        df_index = pd.DataFrame({"SPX_Close": spx_close, "VIX_Close": vix_close}).dropna()

        # Recalcular indicadores técnicos sobre la serie continua ya parcheada
        df_index["SPX_Return"] = df_index["SPX_Close"].pct_change()
        df_index["HV_20D"] = df_index["SPX_Return"].rolling(window=20).std() * np.sqrt(252)
        df_index["Price_to_SMA20"] = df_index["SPX_Close"] / df_index["SPX_Close"].rolling(window=20).mean()
        df_index["Price_to_SMA50"] = df_index["SPX_Close"] / df_index["SPX_Close"].rolling(window=50).mean()

        # Recortar estrictamente al rango común válido
        effective_end = min(df_index.index.max(), end_cutoff)
        df_index = df_index.loc[start_cutoff:effective_end].dropna()

        print("3. Integrando series (Left Join + ffill limitado + circuit breaker options_valid)...")
        master_df = df_index.join(df_options, how="left")

        option_cols = df_options.columns.tolist()
        master_df[option_cols] = master_df[option_cols].ffill(limit=3)
        master_df["VRP"] = master_df["IV_ATM_Call"] - master_df["HV_20D"]

        # Bandera de integridad: True si todas las métricas de opciones están disponibles, False en apagones > 3 días
        master_df["options_valid"] = master_df[option_cols + ["VRP"]].notna().all(axis=1)

        n_invalid = int((~master_df["options_valid"]).sum())
        print(f"   -> Sesiones totales continuas: {len(master_df)} | Sesiones en circuit breaker (options_valid=False): {n_invalid}")

        print(f"4. Guardando dataset procesado en: {self.output_path}")
        master_df.to_parquet(self.output_path, engine="pyarrow")
        return master_df
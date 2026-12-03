import pandas as pd
from src.data.dolt_source import DoltOptionsProcessor
from src.data.yfinance_source import YahooIndexProvider


class DataPipeline:
    def __init__(self, options_csv: str, output_path: str):
        self.options_processor = DoltOptionsProcessor(options_csv)
        self.output_path = output_path

    def run(self) -> pd.DataFrame:
        print("1. Procesando cadena de opciones de DoltHub...")
        df_options = self.options_processor.fetch_data()
        df_options.index = pd.to_datetime(df_options.index)
        df_options = df_options.sort_index()

        # Recorte desde el inicio continuo real (evita la fila aislada de 2019 y el salto de 241 días)
        start_cutoff = max(pd.Timestamp("2020-01-06"), df_options.index.min())
        end_cutoff = min(pd.Timestamp("2025-12-31"), df_options.index.max())

        print("2. Descargando datos del índice SPX y VIX desde Yahoo Finance...")
        # Descargamos 90 días antes para que SMA50 y HV_20D ya estén calculados el 2020-01-06
        start_date_yf = (start_cutoff - pd.Timedelta(days=90)).strftime("%Y-%m-%d")
        end_date_yf = (end_cutoff + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

        index_provider = YahooIndexProvider(start_date=start_date_yf, end_date=end_date_yf)
        df_index = index_provider.fetch_data()
        df_index.index = pd.to_datetime(df_index.index)
        df_index = df_index.sort_index()

        # Ajustar el calendario maestro estrictamente al rango válido de opciones
        df_index = df_index.loc[start_cutoff:end_cutoff]

        print("3. Integrando series temporales por fecha (Left Join + Forward-Fill limitado)...")
        master_df = df_index.join(df_options, how="left")

        # Forward-fill de máximo 3 sesiones SOLO en métricas de opciones (sin look-ahead bias)
        option_cols = df_options.columns.tolist()
        master_df[option_cols] = master_df[option_cols].ffill(limit=3)

        master_df["VRP"] = master_df["IV_ATM_Call"] - master_df["HV_20D"]
        master_df = master_df.dropna()

        print(f"4. Guardando dataset procesado en: {self.output_path}")
        master_df.to_parquet(self.output_path, engine="pyarrow")
        return master_df
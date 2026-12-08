import pandas as pd


class FredIndexProvider:
    """Descarga series oficiales diarias de SP500 y VIXCLS desde FRED como respaldo. Se utilizará para "parchear" el hueco"""

    BASE_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

    def _download_series(self, series_id: str, col_name: str) -> pd.Series:
        url = self.BASE_URL.format(series_id=series_id)
        df = pd.read_csv(url, index_col=0, parse_dates=True, na_values=".")
        serie = pd.to_numeric(df.iloc[:, 0], errors="coerce")
        serie.index = pd.to_datetime(serie.index).tz_localize(None).normalize()
        serie.name = col_name
        return serie.dropna()

    def fetch_data(self, start_date: str, end_date: str) -> pd.DataFrame:
        spx = self._download_series("SP500", "SPX_Close")
        vix = self._download_series("VIXCLS", "VIX_Close") / 100.0  # Misma escala decimal que Yahoo

        df_fred = pd.concat([spx, vix], axis=1).sort_index()
        df_fred = df_fred.loc[start_date:end_date]
        return df_fred.dropna(subset=["SPX_Close", "VIX_Close"])

    
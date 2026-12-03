import os
import pandas as pd
from src.data.pipeline import DataPipeline
from src.genetic.motor_evolutivo import run_genetic_pipeline
from src.backtest.simulator import (
    evaluar_detalle,
    evaluar_buy_and_hold,
    imprimir_comparativa,
)


def main():
    raw_path = "data/raw/spy_options.csv"
    output_path = "data/processed/spx_options_master.parquet"
    os.makedirs("data/processed", exist_ok=True)

    # 1. Cargar o generar el dataset maestro
    if not os.path.exists(output_path):
        print("Ejecutando pipeline de datos...")
        pipeline = DataPipeline(options_csv=raw_path, output_path=output_path)
        df_master = pipeline.run()
    else:
        print(f"Cargando dataset maestro procesado desde: {output_path}")
        df_master = pd.read_parquet(output_path)

    # Orden cronológico estricto antes de dividir
    df_master = df_master.sort_index()

    # 2. División cronológica: 70% In-Sample (Train) / 30% Out-of-Sample (Test)
    split_idx = int(len(df_master) * 0.70)
    df_train = df_master.iloc[:split_idx].copy()
    df_test = df_master.iloc[split_idx:].copy()

    print(f"\nTotal sesiones: {len(df_master)}")
    print(f"  -> In-Sample  (Train 70%): {len(df_train)} días ({df_train.index[0]} a {df_train.index[-1]})")
    print(f"  -> Out-of-Sample (Test 30%): {len(df_test)} días ({df_test.index[0]} a {df_test.index[-1]})")

    # 3. Entrenar el motor evolutivo SOLO con los datos In-Sample
    print("\nIniciando entrenamiento de Programación Genética (solo In-Sample)...")
    best_tree, pset = run_genetic_pipeline(df_train, n_generations=10, pop_size=50)

    # 4. Evaluar en Train y Test frente al baseline Buy & Hold
    gp_train = evaluar_detalle(best_tree, pset, df_train)
    bh_train = evaluar_buy_and_hold(df_train)
    imprimir_comparativa("RESULTADOS IN-SAMPLE (ENTRENAMIENTO - 70%)", gp_train, bh_train)

    gp_test = evaluar_detalle(best_tree, pset, df_test)
    bh_test = evaluar_buy_and_hold(df_test)
    imprimir_comparativa("RESULTADOS OUT-OF-SAMPLE (VALIDACIÓN REAL - 30%)", gp_test, bh_test)


if __name__ == "__main__":
    main()
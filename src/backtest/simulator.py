import numpy as np
from deap import gp


def calcular_metricas(returns: np.ndarray, signals: np.ndarray | None = None) -> dict:
    """Calcula métricas financieras estándar a partir de una serie de retornos diarios."""
    equity_curve = np.cumprod(1.0 + returns)
    total_return = (equity_curve[-1] - 1.0) * 100  # En porcentaje

    std = np.std(returns)
    sharpe = (np.sqrt(252) * (np.mean(returns) / std)) if std > 0 else 0.0

    # Maximum Drawdown (peor caída desde un máximo histórico)
    running_max = np.maximum.accumulate(equity_curve)
    drawdowns = (equity_curve - running_max) / running_max
    max_drawdown = np.min(drawdowns) * 100  # En porcentaje (negativo)

    metrics = {
        "Retorno Total (%)": total_return,
        "Sharpe Anualizado": sharpe,
        "Max Drawdown (%)": max_drawdown,
    }

    if signals is not None:
        metrics["Exposición (%)"] = np.mean(signals != 0) * 100
        metrics["Cambios Posición"] = int(np.sum(np.abs(np.diff(signals)) > 0))
    else:
        metrics["Exposición (%)"] = 100.0
        metrics["Cambios Posición"] = 1

    return metrics


def evaluar_detalle(individual, pset, df) -> dict:
    """Ejecuta un árbol sintáctico sobre un DataFrame respetando el circuit breaker."""
    func = gp.compile(individual, pset)

    p2sma = df["Price_to_SMA20"].values
    vix = df["VIX_Close"].values
    iv_atm = df["IV_ATM_Call"].values
    skew = df["IV_Skew_Put_Call"].values
    vrp = df["VRP"].values
    spx_returns = df["SPX_Return"].values
    options_valid = df["options_valid"].values if "options_valid" in df.columns else np.ones(len(df), dtype=bool)

    signals = np.zeros(len(df))
    for i in range(len(df)):
        if not options_valid[i]:
            # Circuit breaker: mantener la última señal válida sin operar a ciegas
            signals[i] = signals[i - 1] if i > 0 else 0.0
            continue
        try:
            val = func(p2sma[i], vix[i], iv_atm[i], skew[i], vrp[i])
            signals[i] = 1.0 if val > 0.5 else 0.0
        except Exception:
            signals[i] = 0.0

    strategy_returns = np.roll(signals, 1) * spx_returns
    strategy_returns[0] = 0.0

    return calcular_metricas(strategy_returns, signals)


def evaluar_buy_and_hold(df) -> dict:
    """Calcula el rendimiento de la estrategia baseline (comprar y mantener SPX)."""
    spx_returns = df["SPX_Return"].values.copy()
    spx_returns[0] = 0.0  # Alineado con el primer día sin operar de la estrategia
    return calcular_metricas(spx_returns)


def imprimir_comparativa(titulo: str, metricas_gp: dict, metricas_bh: dict):
    """Imprime una tabla comparativa clara por consola."""
    print(f"\n{'=' * 60}")
    print(f" {titulo}")
    print(f"{'=' * 60}")
    print(f"{'Métrica':<22} | {'Estrategia GP':>15} | {'Buy & Hold SPX':>15}")
    print(f"{'-' * 60}")
    for k in metricas_gp:
        val_gp = metricas_gp[k]
        val_bh = metricas_bh[k]
        if isinstance(val_gp, int):
            print(f"{k:<22} | {val_gp:>15d} | {val_bh:>15d}")
        else:
            print(f"{k:<22} | {val_gp:>15.2f} | {val_bh:>15.2f}")
    print(f"{'=' * 60}")
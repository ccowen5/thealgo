"""
Shared strategy logic used by both the backtester (Module 1) and the
screener (Module 2), so the two never drift out of sync.

Dual moving-average crossover:
  signal == 1  short SMA above long SMA -> bullish / be long
  signal == 0  short SMA at/below long SMA -> bearish / be flat
A change in `signal` between two consecutive bars is a fresh crossover event.
"""
import pandas as pd

from common.config import SHORT_WINDOW, LONG_WINDOW


def generate_signals(prices: pd.DataFrame, short_window: int = SHORT_WINDOW,
                      long_window: int = LONG_WINDOW) -> pd.DataFrame:
    df = prices.copy()
    df["sma_short"] = df["Close"].rolling(window=short_window).mean()
    df["sma_long"] = df["Close"].rolling(window=long_window).mean()
    df = df.dropna(subset=["sma_short", "sma_long"]).copy()
    df["signal"] = (df["sma_short"] > df["sma_long"]).astype(int)
    return df


def explain_signal(row: pd.Series, action: str, short_window: int = SHORT_WINDOW,
                    long_window: int = LONG_WINDOW) -> str:
    direction = "crossed above" if action == "BUY" else "crossed below"
    bias = "bullish" if action == "BUY" else "bearish"
    return (
        f"{short_window}-day SMA (${row['sma_short']:.2f}) {direction} the "
        f"{long_window}-day SMA (${row['sma_long']:.2f}) as of {row.name.date()} "
        f"- a {bias} momentum crossover."
    )

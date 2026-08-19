"""
Historical signal expectancy: for every past fresh BUY crossover, what
actually happened to price over the next 1 week / 1 month / 3 months.

This is a backward-looking track record, not a prediction - it's used to
decide whether a live signal has historically been worth acting on before
a human is even asked to approve it.
"""
import pandas as pd

from common.config import EXPECTANCY_HORIZONS, GATE_HORIZON, MIN_EXPECTED_RETURN, MIN_SAMPLE_SIZE, MIN_WIN_RATE


def find_buy_events(signals: pd.DataFrame) -> list:
    """Dates where `signal` freshly flips from 0 to 1 (a fresh bullish crossover)."""
    flips = signals["signal"].diff()
    return list(signals.index[flips == 1])


def forward_returns(signals: pd.DataFrame, event_dates: list, horizons: dict = EXPECTANCY_HORIZONS) -> pd.DataFrame:
    """Per event date, the % price change over each horizon (NaN if not enough future data yet)."""
    closes = signals["Close"]
    rows = []
    for date in event_dates:
        pos = closes.index.get_loc(date)
        row = {"date": date}
        for label, days in horizons.items():
            target = pos + days
            row[label] = float(closes.iloc[target] / closes.iloc[pos] - 1) if target < len(closes) else None
        rows.append(row)
    return pd.DataFrame(rows).set_index("date") if rows else pd.DataFrame(columns=list(horizons))


def summarize(events: pd.DataFrame, horizons: dict = EXPECTANCY_HORIZONS) -> dict:
    """mean / median / win_rate / sample size per horizon."""
    summary = {}
    for label in horizons:
        col = events[label].dropna() if label in events else pd.Series(dtype=float)
        if col.empty:
            summary[label] = {"mean": None, "median": None, "win_rate": None, "n": 0}
        else:
            summary[label] = {
                "mean": float(col.mean()),
                "median": float(col.median()),
                "win_rate": float((col > 0).mean()),
                "n": int(col.shape[0]),
            }
    return summary


def format_summary(summary: dict, horizons: dict = EXPECTANCY_HORIZONS) -> str:
    parts = []
    for label in horizons:
        s = summary.get(label, {})
        if s.get("n"):
            parts.append(f"{label}: avg {s['mean']:+.1%}, win rate {s['win_rate']:.0%} (n={s['n']})")
        else:
            parts.append(f"{label}: no data")
    return " | ".join(parts)


def resolve_gate_stats(per_ticker_summary: dict | None, pooled_summary: dict | None,
                        horizon: str = GATE_HORIZON, min_n: int = MIN_SAMPLE_SIZE):
    """Pick per-ticker stats if there's enough sample, else fall back to pooled. Returns (stats, source)."""
    per_ticker_h = (per_ticker_summary or {}).get(horizon)
    if per_ticker_h and per_ticker_h.get("n", 0) >= min_n:
        return per_ticker_h, "per-ticker"
    pooled_h = (pooled_summary or {}).get(horizon)
    if pooled_h and pooled_h.get("n", 0) > 0:
        return pooled_h, "pooled"
    return None, None


def passes_gate(stats: dict, min_return: float = MIN_EXPECTED_RETURN, min_win_rate: float = MIN_WIN_RATE) -> bool:
    return stats["mean"] is not None and stats["mean"] >= min_return and stats["win_rate"] >= min_win_rate

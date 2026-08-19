"""
Module 1 - Ingestion & Analysis Layer.

Fetches historical daily bars via yfinance, runs the dual-SMA-crossover
strategy, and backtests it against a buy-and-hold benchmark. Signals are
shifted forward one bar before being applied, so a trade can only use
information that was actually available at the time (no look-ahead bias),
and a per-trade cost is charged to approximate transaction friction.

Run: python run_backtest.py --tickers AAPL MSFT --start 2018-01-01 --plot
"""
import argparse

import pandas as pd
import yfinance as yf

from common import config
from common.strategy import generate_signals


def fetch_history(ticker: str, start: str, end: str | None) -> pd.DataFrame:
    df = yf.download(ticker, start=start, end=end, progress=False, auto_adjust=True)
    if df.empty:
        raise ValueError(f"No data returned for {ticker}. Check the ticker symbol.")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df


def run_backtest(ticker: str, start: str = config.BACKTEST_START, end: str | None = config.BACKTEST_END,
                  cost_bps: float = config.TRANSACTION_COST_BPS) -> dict:
    raw = fetch_history(ticker, start, end)
    signals = generate_signals(raw)

    # Decide today's position using the PRIOR bar's signal - the signal computed
    # off today's close could not have been acted on until tomorrow.
    signals["position"] = signals["signal"].shift(1).fillna(0)

    signals["daily_return"] = signals["Close"].pct_change().fillna(0)
    signals["trade"] = signals["position"].diff().abs().fillna(0)
    signals["cost"] = signals["trade"] * (cost_bps / 10_000)

    signals["strategy_return"] = signals["position"] * signals["daily_return"] - signals["cost"]
    signals["strategy_cum"] = (1 + signals["strategy_return"]).cumprod()
    signals["buyhold_cum"] = (1 + signals["daily_return"]).cumprod()

    running_max = signals["strategy_cum"].cummax()
    drawdown = (signals["strategy_cum"] - running_max) / running_max

    return {
        "ticker": ticker,
        "data": signals,
        "strategy_total_return": signals["strategy_cum"].iloc[-1] - 1,
        "buyhold_total_return": signals["buyhold_cum"].iloc[-1] - 1,
        "n_trades": int(signals["trade"].sum()),
        "max_drawdown": drawdown.min(),
    }


def print_report(result: dict):
    print(f"\n=== {result['ticker']} backtest ({config.SHORT_WINDOW}/{config.LONG_WINDOW} SMA crossover) ===")
    print(f"Strategy cumulative return  : {result['strategy_total_return']:+.2%}")
    print(f"Buy & hold cumulative return: {result['buyhold_total_return']:+.2%}")
    print(f"Number of trades            : {result['n_trades']}")
    print(f"Max drawdown                : {result['max_drawdown']:.2%}")


def plot_result(result: dict):
    import matplotlib.pyplot as plt

    df = result["data"]
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(df.index, df["strategy_cum"], label="Strategy")
    ax.plot(df.index, df["buyhold_cum"], label="Buy & Hold")
    ax.set_title(f"{result['ticker']} - Strategy vs Buy & Hold")
    ax.set_ylabel("Growth of $1")
    ax.legend()
    out_path = config.DATA_DIR / f"{result['ticker']}_backtest.png"
    fig.savefig(out_path, bbox_inches="tight")
    plt.close(fig)
    print(f"Chart saved to {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Backtest the dual-SMA-crossover strategy.")
    parser.add_argument("--tickers", nargs="+", default=config.TICKERS)
    parser.add_argument("--start", default=config.BACKTEST_START)
    parser.add_argument("--end", default=config.BACKTEST_END)
    parser.add_argument("--plot", action="store_true", help="Save a PNG chart per ticker to data/")
    args = parser.parse_args()

    for ticker in args.tickers:
        result = run_backtest(ticker, start=args.start, end=args.end)
        print_report(result)
        if args.plot:
            plot_result(result)


if __name__ == "__main__":
    main()

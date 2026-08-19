"""
Module 1 - Historical signal expectancy report.

For every past fresh BUY crossover (per ticker, using the same dual-SMA
strategy as the backtester/screener), measures what actually happened to
price over the next 1 week / 1 month / 3 months - per ticker AND pooled
across the whole set. This is a backward-looking track record, not a
prediction, and it's what Module 2's screener checks before recommending
a fresh BUY signal.

Run: python run_expectancy.py --tickers AAPL MSFT SPY --start 2018-01-01
Writes data/expectancy.json, which the screener reads.
"""
import argparse
import json
from datetime import datetime, timezone

import pandas as pd

from common import config
from common.expectancy import find_buy_events, forward_returns, format_summary, summarize
from common.strategy import generate_signals
from module1_backtest.backtest import fetch_history


def build_ticker_events(ticker: str, start: str, end) -> pd.DataFrame:
    raw = fetch_history(ticker, start, end)
    signals = generate_signals(raw)
    events = find_buy_events(signals)
    fr = forward_returns(signals, events)
    fr["ticker"] = ticker
    return fr


def main():
    parser = argparse.ArgumentParser(description="Build the historical signal-expectancy report.")
    parser.add_argument("--tickers", nargs="+", default=config.TICKERS)
    parser.add_argument("--start", default=config.BACKTEST_START)
    parser.add_argument("--end", default=config.BACKTEST_END)
    args = parser.parse_args()

    per_ticker = {}
    all_events = []
    for ticker in args.tickers:
        try:
            fr = build_ticker_events(ticker, args.start, args.end)
        except Exception as exc:
            print(f"[{ticker}] error: {exc}")
            continue
        summary = summarize(fr)
        per_ticker[ticker] = summary
        all_events.append(fr)
        print(f"\n=== {ticker} ({fr.shape[0]} historical BUY signals) ===")
        print(format_summary(summary))

    pooled_events = pd.concat(all_events) if all_events else pd.DataFrame()
    pooled_summary = summarize(pooled_events) if not pooled_events.empty else {}
    print(f"\n=== Pooled across {len(all_events)} tickers ({pooled_events.shape[0]} total events) ===")
    print(format_summary(pooled_summary))

    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tickers": args.tickers,
        "start": args.start,
        "per_ticker": per_ticker,
        "pooled": pooled_summary,
    }
    config.EXPECTANCY_FILE.write_text(json.dumps(output, indent=2))
    print(f"\nSaved to {config.EXPECTANCY_FILE}")


if __name__ == "__main__":
    main()

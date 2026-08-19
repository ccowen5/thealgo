"""
Module 2 - Intraday Screener.

Pulls the most recent daily bar for each watch-listed ticker, checks whether
the dual-SMA-crossover signal has JUST flipped since the last run, sizes a
candidate trade at <= 5% of paper-account cash, and hands off to the
Module 3 human-in-the-loop approval gate.

This is a single-shot script: it checks all tickers once and exits. Trigger
it manually, or schedule it (cron / Windows Task Scheduler) to run once a
day after market close.

Run: python run_screener.py
"""
import argparse
import json

import pandas as pd
import yfinance as yf

from common import config
from common.expectancy import format_summary, passes_gate, resolve_gate_stats
from common.strategy import generate_signals, explain_signal
from module3_execution import alpaca_client
from module3_execution.approval import request_approval, log_rejection


def load_last_signals() -> dict:
    if config.SIGNAL_STATE_FILE.exists():
        return json.loads(config.SIGNAL_STATE_FILE.read_text())
    return {}


def save_last_signals(state: dict):
    config.SIGNAL_STATE_FILE.write_text(json.dumps(state, indent=2))


def load_expectancy() -> dict:
    if config.EXPECTANCY_FILE.exists():
        return json.loads(config.EXPECTANCY_FILE.read_text())
    print("(!) No data/expectancy.json found - run `python run_expectancy.py` first. "
          "BUY signals will be shown without a historical-edge check.")
    return {}


def fetch_latest_bar_history(ticker: str) -> pd.DataFrame:
    # A full year of history comfortably covers the long SMA window's warm-up.
    df = yf.download(ticker, period="1y", progress=False, auto_adjust=True)
    if df.empty:
        raise ValueError(f"No data returned for {ticker}.")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df


def size_trade(action: str, ticker: str, price: float) -> int:
    if action == "BUY":
        account = alpaca_client.get_account()
        budget = float(account.cash) * config.MAX_POSITION_PCT
        return max(int(budget // price), 0)
    # SELL closes an existing long position - there's no "buy budget" to size against.
    position = alpaca_client.get_position(ticker)
    return int(float(position.qty)) if position else 0


def screen_ticker(ticker: str, last_signals: dict, expectancy: dict):
    df = generate_signals(fetch_latest_bar_history(ticker))
    if df.empty:
        print(f"[{ticker}] not enough history to compute a signal, skipping.")
        return

    latest = df.iloc[-1]
    current_signal = int(latest["signal"])
    previous_signal = last_signals.get(ticker)
    last_signals[ticker] = current_signal  # always record, even when no trade fires

    if previous_signal is None:
        print(f"[{ticker}] baseline signal recorded ({'BUY' if current_signal else 'SELL'}); no trade on first run.")
        return

    if current_signal == previous_signal:
        print(f"[{ticker}] no fresh crossover (signal unchanged).")
        return

    action = "BUY" if current_signal == 1 else "SELL"
    price = float(latest["Close"])

    reasoning = explain_signal(latest, action)

    # Only gate entries (BUY). A SELL exits an existing position for risk
    # management, so it should never be blocked by a historical-edge check.
    if action == "BUY":
        per_ticker = expectancy.get("per_ticker", {}).get(ticker)
        pooled = expectancy.get("pooled")
        gate_stats, source = resolve_gate_stats(per_ticker, pooled)

        expectancy_lines = []
        if per_ticker:
            expectancy_lines.append(f"  per-ticker : {format_summary(per_ticker)}")
        if pooled:
            expectancy_lines.append(f"  pooled     : {format_summary(pooled)}")
        if expectancy_lines:
            reasoning += "\nHistorical outcomes after this signal:\n" + "\n".join(expectancy_lines)

        if gate_stats is not None and not passes_gate(gate_stats):
            print(f"[{ticker}] fresh BUY signal, but historical {config.GATE_HORIZON} edge doesn't clear the bar "
                  f"(avg {gate_stats['mean']:+.1%}, win rate {gate_stats['win_rate']:.0%}, source={source}) "
                  f"vs. min {config.MIN_EXPECTED_RETURN:+.1%} / {config.MIN_WIN_RATE:.0%} required - skipping.")
            return
        if gate_stats is None:
            print(f"[{ticker}] no historical expectancy data available for this signal - "
                  f"showing it anyway, but there's no track record backing it.")

    qty = size_trade(action, ticker, price)
    if qty <= 0:
        print(f"[{ticker}] fresh {action} signal, but sized quantity is 0 "
              f"(insufficient cash or no open position) - skipping.")
        return

    approved = request_approval(ticker=ticker, action=action, qty=qty, price=price, reasoning=reasoning)

    if approved:
        alpaca_client.submit_market_order(ticker, qty, action)
    else:
        log_rejection(ticker, action, qty, price, reasoning)


def main():
    parser = argparse.ArgumentParser(description="Run the daily signal screener.")
    parser.add_argument("--tickers", nargs="+", default=config.TICKERS)
    args = parser.parse_args()

    last_signals = load_last_signals()
    expectancy = load_expectancy()
    for ticker in args.tickers:
        try:
            screen_ticker(ticker, last_signals, expectancy)
        except Exception as exc:
            print(f"[{ticker}] error: {exc}")
    save_last_signals(last_signals)


if __name__ == "__main__":
    main()

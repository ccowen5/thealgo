"""
Module 3a - Human-in-the-loop approval gate.

Displays the proposed trade and the mathematical reasoning behind it, then
blocks on a y/n prompt before anything is sent to Alpaca. Rejections are
never executed - they're appended to a local log instead.
"""
from datetime import datetime, timezone

from common import config


def request_approval(ticker: str, action: str, qty: int, price: float, reasoning: str) -> bool:
    notional = qty * price
    print("\n" + "=" * 60)
    print("TRADE SIGNAL - APPROVAL REQUIRED")
    print("=" * 60)
    print(f"Ticker            : {ticker}")
    print(f"Action            : {action}")
    print(f"Recommended amount: {qty} shares (~${notional:,.2f})")
    reasoning_lines = reasoning.splitlines()
    print(f"Reasoning         : {reasoning_lines[0]}")
    for line in reasoning_lines[1:]:
        print(f"                    {line}")
    print("=" * 60)

    while True:
        choice = input("Approve this trade? [y/n]: ").strip().lower()
        if choice in ("y", "yes"):
            return True
        if choice in ("n", "no"):
            return False
        print("Please enter 'y' or 'n'.")


def log_rejection(ticker: str, action: str, qty: int, price: float, reasoning: str):
    timestamp = datetime.now(timezone.utc).isoformat()
    flat_reasoning = " / ".join(reasoning.splitlines())
    line = f"{timestamp}\tREJECTED\t{ticker}\t{action}\t{qty} shares @ ${price:.2f}\t{flat_reasoning}\n"
    with config.REJECTION_LOG_FILE.open("a") as f:
        f.write(line)
    print(f"[{ticker}] rejection logged to {config.REJECTION_LOG_FILE}")

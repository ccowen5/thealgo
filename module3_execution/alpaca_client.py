"""
Module 3b - thin wrapper around the Alpaca paper-trading API.

This is the only file that constructs order requests, and it hard-codes
paper=True so this PoC can never accidentally touch a live account.
"""
from alpaca.common.exceptions import APIError
from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.trading.requests import MarketOrderRequest

from common import config

if not config.ALPACA_API_KEY or not config.ALPACA_SECRET_KEY:
    raise RuntimeError(
        "ALPACA_API_KEY / ALPACA_SECRET_KEY are not set. Copy .env.example to .env "
        "and fill in your Alpaca PAPER TRADING credentials."
    )

_client = TradingClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=True)


def get_account():
    return _client.get_account()


def get_position(ticker: str):
    """Return the open position for `ticker`, or None if there isn't one."""
    try:
        return _client.get_open_position(ticker)
    except APIError:
        return None


def submit_market_order(ticker: str, qty: int, action: str):
    side = OrderSide.BUY if action == "BUY" else OrderSide.SELL
    order = MarketOrderRequest(
        symbol=ticker,
        qty=qty,
        side=side,
        time_in_force=TimeInForce.DAY,
    )
    result = _client.submit_order(order)
    print(f"[{ticker}] {action} order submitted to Alpaca PAPER account "
          f"(id={result.id}, status={result.status}).")
    return result

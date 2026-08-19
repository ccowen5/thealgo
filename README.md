# thealgo — HITL Algorithmic Trading PoC

A deliberately small, sequential, human-in-the-loop trading PoC for US
equities. Three modules, run in order:

1. **Module 1 — Backtest & Expectancy** (`module1_backtest/`): historical
   dual-SMA-crossover backtest vs. buy-and-hold, plus a historical-expectancy
   report (what actually happened after past BUY signals), both via `yfinance`.
2. **Module 2 — Screener** (`module2_screener/`): single-shot daily check for
   fresh crossover signals across a watchlist, gated by historical expectancy,
   with 5%-of-cash position sizing.
3. **Module 3 — Approval & Execution** (`module3_execution/`): terminal
   y/n approval gate; approved trades go to Alpaca **paper trading** only,
   rejections are logged to `logs/rejections.log`.

No message buses, no C++ extensions, no autonomous execution loop, no
sentiment model — a trade only ever reaches Alpaca after an explicit `y` at
the keyboard.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then fill in your Alpaca PAPER keys
```

Get paper-trading API keys at
https://app.alpaca.markets/paper/dashboard/overview — Module 1 (backtest)
needs no keys at all; only Module 2/3 (screener + execution) touch Alpaca.

## 1. Run the backtest first

```bash
python run_backtest.py --tickers AAPL MSFT SPY --start 2018-01-01 --plot
```

Prints strategy vs. buy-and-hold cumulative return, trade count, and max
drawdown per ticker. `--plot` saves an equity-curve PNG to `data/`.

Signals are shifted forward one bar before being applied (so a trade only
ever uses information that was actually available at decision time) and a
per-trade cost (`TRANSACTION_COST_BPS` in `common/config.py`) is charged on
every position change to approximate slippage/commissions.

## 2. Build the historical expectancy report

```bash
python run_expectancy.py --tickers AAPL MSFT SPY NVDA AMZN --start 2018-01-01
```

For every past fresh BUY crossover, this measures what price actually did
over the next 1 week / 1 month / 3 months — per ticker, and pooled across
the whole set. It's a **backward-looking track record, not a prediction**:
"the last N times this crossover fired, price was up X% Y% of the time Z
trading days later." Results are saved to `data/expectancy.json`. Re-run
this periodically (e.g. whenever you re-run the backtest) to keep it current.

## 3. Run the screener

```bash
python run_screener.py --tickers AAPL MSFT SPY
```

For each ticker: pulls ~1y of daily bars, recomputes the signal, and
compares it against the signal recorded on the *previous* run
(`data/last_signals.json`). Only a fresh flip (not a resting Buy/Sell state)
triggers a proposed trade. The very first run for a ticker just records a
baseline — it can't know if that's "fresh" yet.

A fresh **BUY** is then checked against `data/expectancy.json`: it's only
shown to you if the relevant historical average return and win rate clear
the minimum bar (`GATE_HORIZON`, `MIN_EXPECTED_RETURN`, `MIN_WIN_RATE` in
`common/config.py` — default: ≥2% average 1-month forward return, ≥55% win
rate). If a ticker's own history is too thin (<`MIN_SAMPLE_SIZE` events),
it falls back to the pooled-watchlist stats instead. A fresh **SELL** is
never gated this way — it's an exit from an existing position, i.e. risk
management, not a new bet, so it always reaches the approval prompt.

Intended to be run once per day (manually, or via cron / Windows Task
Scheduler) after the market closes.

## 4. Approve or reject

When a signal clears the gate, you'll see:

```
============================================================
TRADE SIGNAL - APPROVAL REQUIRED
============================================================
Ticker            : NVDA
Action            : BUY
Recommended amount: 12 shares (~$2,340.00)
Reasoning         : 20-day SMA ($195.10) crossed above the 50-day SMA
                    ($192.44) as of 2026-08-18 - a bullish momentum crossover.
                    Historical outcomes after this signal:
                      per-ticker : 1w: avg +3.0%, win rate 64% (n=25) | 1m: avg +4.9%, win rate 67% (n=24) | 3m: avg +12.8%, win rate 79% (n=24)
                      pooled     : 1w: avg +0.8%, win rate 53% (n=115) | 1m: avg +1.8%, win rate 59% (n=112) | 3m: avg +7.4%, win rate 74% (n=111)
============================================================
Approve this trade? [y/n]:
```

- `y` → a market order is submitted to your Alpaca **paper** account.
- `n` → nothing is sent; the rejection is appended to `logs/rejections.log`.

## Configuration

All tunables live in `common/config.py`: watchlist, SMA windows, backtest
date range, transaction cost, the 5% max-position-size cap
(`MAX_POSITION_PCT`), and the expectancy-gate settings (`GATE_HORIZON`,
`MIN_EXPECTED_RETURN`, `MIN_WIN_RATE`, `MIN_SAMPLE_SIZE`).

## Directory structure

```
thealgo/
├── run_backtest.py          # Module 1 entry point (equity-curve backtest)
├── run_expectancy.py        # Module 1 entry point (historical signal expectancy)
├── run_screener.py          # Module 2 entry point (invokes Module 3)
├── common/
│   ├── config.py            # all tunables + Alpaca env loading
│   ├── strategy.py          # shared dual-SMA-crossover logic
│   └── expectancy.py        # historical forward-return stats + gate logic
├── module1_backtest/
│   ├── backtest.py
│   └── expectancy_report.py
├── module2_screener/
│   └── screener.py
├── module3_execution/
│   ├── approval.py          # HITL prompt + rejection logging
│   └── alpaca_client.py     # paper=True Alpaca wrapper (only place orders are built)
├── data/                    # last_signals.json, expectancy.json, backtest PNGs
└── logs/                    # rejections.log
```

## Safety notes

- `module3_execution/alpaca_client.py` hard-codes `paper=True` — there is no
  code path to a live account in this repo.
- The screener never executes anything itself; it only ever reaches Module 3,
  which always blocks on keyboard input before calling Alpaca.

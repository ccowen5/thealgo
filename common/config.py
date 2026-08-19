import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

# --- Watchlist ---
TICKERS = ["AAPL", "MSFT", "SPY", "NVDA", "AMZN"]

# --- Strategy parameters (dual SMA crossover) ---
SHORT_WINDOW = 20
LONG_WINDOW = 50

# --- Backtest parameters ---
BACKTEST_START = "2018-01-01"
BACKTEST_END = None  # None = through today
TRANSACTION_COST_BPS = 5  # friction charged per position change (basis points)

# --- Risk / position sizing ---
MAX_POSITION_PCT = 0.05  # never commit more than 5% of account cash to a single trade

# --- Historical signal expectancy (Module 1 report -> Module 2 gate) ---
# Backward-looking track record, not a prediction: "the last N times this
# crossover fired, price was up X% Y% of the time Z trading days later."
EXPECTANCY_HORIZONS = {"1w": 5, "1m": 21, "3m": 63}  # trading days
GATE_HORIZON = "1m"          # which horizon has to clear the bar to recommend a BUY
MIN_EXPECTED_RETURN = 0.04   # require >= 4% average historical forward return at GATE_HORIZON
MIN_WIN_RATE = 0.70          # and at least 70% of past instances were profitable
MIN_SAMPLE_SIZE = 5          # per-ticker events below this fall back to the pooled-watchlist stats

# --- Alpaca (paper trading only) ---
ALPACA_API_KEY = os.getenv("ALPACA_API_KEY", "")
ALPACA_SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "")

# --- Local persistence ---
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
SIGNAL_STATE_FILE = DATA_DIR / "last_signals.json"
REJECTION_LOG_FILE = LOGS_DIR / "rejections.log"
EXPECTANCY_FILE = DATA_DIR / "expectancy.json"

DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

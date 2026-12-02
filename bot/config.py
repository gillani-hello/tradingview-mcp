"""
Bot configuration — loaded from .env
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── Telegram ────────────────────────────────────────────────────────────────
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ── Instrument ───────────────────────────────────────────────────────────────
SYMBOL          = "BTCUSDT"          # Binance symbol (no .P for WebSocket)
TV_SYMBOL       = "BTCUSDT.P"        # TradingView symbol
TV_EXCHANGE     = "BINANCE"
TV_SCREENER     = "crypto"

# ── Killzones (UTC hours, inclusive start, exclusive end) ────────────────────
SESSIONS = {
    "London":   (8,  12),
    "New York": (13, 17),
}

# ── Swing detection ──────────────────────────────────────────────────────────
SWING_LOOKBACK  = 5      # candles each side to confirm a swing
CANDLE_BUFFER   = 150    # how many 5M candles to keep in memory

# ── HTF bias poll interval ───────────────────────────────────────────────────
HTF_POLL_SECS   = 300    # re-check TradingView every 5 minutes

# ── Alert cooldown after CHoCH (seconds) ─────────────────────────────────────
CHOCH_COOLDOWN  = 1800   # 30 minutes — then reset state

# ── Minimum HTF buy/sell signals to call bias strong ────────────────────────
MIN_BUY_SIGNALS  = 10    # out of 26 total indicators
MIN_SELL_SIGNALS = 10

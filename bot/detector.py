"""
Signal detector — swing highs/lows, liquidity grabs, CHoCH.
All logic operates on a list of closed 5M candles.

Candle dict format:
    {
        "time":  int (unix ms),
        "open":  float,
        "high":  float,
        "low":   float,
        "close": float,
        "vol":   float,
    }
"""
from bot.config import SWING_LOOKBACK


# ── Swing detection ─────────────────────────────────────────────────────────

def find_swings(candles: list[dict]) -> list[dict]:
    """
    Return a list of confirmed swing highs and lows.
    A swing high: its high is the highest among SWING_LOOKBACK candles on each side.
    A swing low:  its low  is the lowest  among SWING_LOOKBACK candles on each side.
    Only candles with enough neighbours are checked.
    """
    n = SWING_LOOKBACK
    swings = []
    for i in range(n, len(candles) - n):
        window = candles[i - n: i + n + 1]
        c = candles[i]

        if c["high"] == max(w["high"] for w in window):
            swings.append({
                "type":  "high",
                "price": c["high"],
                "idx":   i,
                "time":  c["time"],
            })
        if c["low"] == min(w["low"] for w in window):
            swings.append({
                "type":  "low",
                "price": c["low"],
                "idx":   i,
                "time":  c["time"],
            })

    return swings


# ── Liquidity grab detection ─────────────────────────────────────────────────

def detect_liquidity_grab(candle: dict, swings: list[dict], candle_idx: int) -> dict | None:
    """
    Check if a CLOSED candle swept a recent swing level.

    Bullish grab: wick below a swing LOW, candle closes ABOVE it.
    Bearish grab: wick above a swing HIGH, candle closes BELOW it.

    Only check the 10 most recent swings to avoid stale levels.
    """
    recent = [s for s in swings if s["idx"] < candle_idx][-10:]

    for swing in reversed(recent):
        if swing["type"] == "low":
            if candle["low"] < swing["price"] and candle["close"] > swing["price"]:
                return {
                    "direction":   "BULLISH",   # expecting move up
                    "swept_level": swing["price"],
                    "swing_idx":   swing["idx"],
                    "grab_idx":    candle_idx,
                }
        elif swing["type"] == "high":
            if candle["high"] > swing["price"] and candle["close"] < swing["price"]:
                return {
                    "direction":   "BEARISH",   # expecting move down
                    "swept_level": swing["price"],
                    "swing_idx":   swing["idx"],
                    "grab_idx":    candle_idx,
                }
    return None


# ── CHoCH detection ──────────────────────────────────────────────────────────

def detect_choch(candle: dict, candle_idx: int,
                 grab: dict, swings: list[dict]) -> dict | None:
    """
    After a liquidity grab, detect CHoCH:

    Bullish grab → CHoCH = 5M candle CLOSES ABOVE the last swing HIGH that
                           formed BEFORE the grab.
    Bearish grab → CHoCH = 5M candle CLOSES BELOW the last swing LOW that
                           formed BEFORE the grab.

    Returns a dict with the CHoCH level and trade direction, or None.
    """
    grab_idx = grab["grab_idx"]

    if grab["direction"] == "BULLISH":
        # Find the most recent swing HIGH before the grab
        pre_grab_highs = [
            s for s in swings
            if s["type"] == "high" and s["idx"] < grab_idx
        ]
        if not pre_grab_highs:
            return None
        ref_swing = pre_grab_highs[-1]   # most recent

        if candle["close"] > ref_swing["price"]:
            return {
                "direction":   "LONG",
                "choch_level": ref_swing["price"],
                "swept_level": grab["swept_level"],
                "choch_idx":   candle_idx,
            }

    elif grab["direction"] == "BEARISH":
        pre_grab_lows = [
            s for s in swings
            if s["type"] == "low" and s["idx"] < grab_idx
        ]
        if not pre_grab_lows:
            return None
        ref_swing = pre_grab_lows[-1]

        if candle["close"] < ref_swing["price"]:
            return {
                "direction":   "SHORT",
                "choch_level": ref_swing["price"],
                "swept_level": grab["swept_level"],
                "choch_idx":   candle_idx,
            }

    return None


# ── SL estimator ─────────────────────────────────────────────────────────────

def estimate_sl(candles: list[dict], choch: dict) -> float:
    """
    Estimate stop loss: the low (for LONG) or high (for SHORT) of the candle
    that formed the liquidity grab, with a small buffer.
    """
    grab_idx = choch.get("choch_idx", len(candles) - 1)
    # Look back a few candles around the grab to find the wick extreme
    start = max(0, grab_idx - 5)
    window = candles[start: grab_idx + 1]

    if choch["direction"] == "LONG":
        extreme = min(c["low"] for c in window)
        return round(extreme * 0.9995, 1)   # 0.05% buffer below
    else:
        extreme = max(c["high"] for c in window)
        return round(extreme * 1.0005, 1)   # 0.05% buffer above

"""
HTF Bias Checker — polls TradingView every 5 minutes.
Returns overall direction (LONG / SHORT / NEUTRAL) + per-TF breakdown.
"""
from tradingview_ta import TA_Handler, Interval
from bot.config import TV_SYMBOL, TV_EXCHANGE, TV_SCREENER

TF_MAP = {
    "weekly": Interval.INTERVAL_1_WEEK,
    "daily":  Interval.INTERVAL_1_DAY,
    "4h":     Interval.INTERVAL_4_HOURS,
    "1h":     Interval.INTERVAL_1_HOUR,
    "30m":    Interval.INTERVAL_30_MINUTES,
}


def _fetch(interval) -> dict | None:
    try:
        h = TA_Handler(symbol=TV_SYMBOL, screener=TV_SCREENER,
                       exchange=TV_EXCHANGE, interval=interval)
        a = h.get_analysis()
        return {
            "rec":     a.summary["RECOMMENDATION"],
            "buy":     a.summary["BUY"],
            "sell":    a.summary["SELL"],
            "neutral": a.summary["NEUTRAL"],
            "close":   a.indicators.get("close", 0),
            "rsi":     a.indicators.get("RSI"),
            "ema20":   a.indicators.get("EMA20"),
            "sma50":   a.indicators.get("SMA50"),
        }
    except Exception as e:
        print(f"[HTF] Error fetching {interval}: {e}")
        return None


def _direction(rec: str) -> str:
    if "BUY"  in rec: return "BULLISH"
    if "SELL" in rec: return "BEARISH"
    return "NEUTRAL"


def fetch_bias() -> dict:
    """
    Returns:
        {
          "direction": "LONG" | "SHORT" | "NEUTRAL",
          "weekly": "BULLISH/BEARISH/NEUTRAL",
          "daily":  ...,
          "4h":     ...,
          "1h":     ...,
          "30m":    ...,
          "price":  float,
          "rsi_5m": float | None,
          "aligned": bool,   # weekly + daily pointing same way
          "htf_votes": {"BULLISH": N, "BEARISH": N, "NEUTRAL": N}  # 4H+1H+30M
        }
    """
    results = {}
    for label, iv in TF_MAP.items():
        results[label] = _fetch(iv)

    price = results["daily"]["close"] if results.get("daily") else 0.0

    weekly_dir = _direction(results["weekly"]["rec"]) if results.get("weekly") else "NEUTRAL"
    daily_dir  = _direction(results["daily"]["rec"])  if results.get("daily")  else "NEUTRAL"

    htf_dirs = []
    for tf in ("4h", "1h", "30m"):
        if results.get(tf):
            htf_dirs.append(_direction(results[tf]["rec"]))

    votes = {
        "BULLISH": htf_dirs.count("BULLISH"),
        "BEARISH": htf_dirs.count("BEARISH"),
        "NEUTRAL": htf_dirs.count("NEUTRAL"),
    }

    aligned = weekly_dir == daily_dir and weekly_dir != "NEUTRAL"

    # Overall direction:  weekly + daily must agree; majority of 4H/1H/30M confirm
    if aligned and weekly_dir == "BULLISH" and votes["BULLISH"] >= 2:
        direction = "LONG"
    elif aligned and weekly_dir == "BEARISH" and votes["BEARISH"] >= 2:
        direction = "SHORT"
    else:
        direction = "NEUTRAL"

    def rec_str(tf):
        if results.get(tf):
            return results[tf]["rec"].replace("_", " ")
        return "N/A"

    return {
        "direction":  direction,
        "weekly":     rec_str("weekly"),
        "daily":      rec_str("daily"),
        "4h":         rec_str("4h"),
        "1h":         rec_str("1h"),
        "30m":        rec_str("30m"),
        "price":      price,
        "aligned":    aligned,
        "htf_votes":  votes,
        "weekly_dir": weekly_dir,
        "daily_dir":  daily_dir,
    }

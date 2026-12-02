"""
TradingView MCP Server
Connects Claude to TradingView market data, technical analysis, and screening tools.
Compatible with mcp >= 2.0.0
"""

import asyncio
from typing import Optional
from mcp.server import MCPServer

# ---------------------------------------------------------------------------
# Interval mapping helpers
# ---------------------------------------------------------------------------

TV_TA_INTERVALS = {
    "1m":  "INTERVAL_1_MINUTE",
    "5m":  "INTERVAL_5_MINUTES",
    "15m": "INTERVAL_15_MINUTES",
    "30m": "INTERVAL_30_MINUTES",
    "1h":  "INTERVAL_1_HOUR",
    "2h":  "INTERVAL_2_HOURS",
    "4h":  "INTERVAL_4_HOURS",
    "1d":  "INTERVAL_1_DAY",
    "1W":  "INTERVAL_1_WEEK",
    "1M":  "INTERVAL_1_MONTH",
}

TV_FEED_INTERVALS = {
    "1m":  "in_1_minute",
    "3m":  "in_3_minute",
    "5m":  "in_5_minute",
    "15m": "in_15_minute",
    "30m": "in_30_minute",
    "45m": "in_45_minute",
    "1h":  "in_1_hour",
    "2h":  "in_2_hour",
    "3h":  "in_3_hour",
    "4h":  "in_4_hour",
    "1d":  "in_daily",
    "1W":  "in_weekly",
    "1M":  "in_monthly",
}

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _screener_for_exchange(exchange: str) -> str:
    mapping = {
        "NASDAQ": "america", "NYSE": "america", "AMEX": "america",
        "BINANCE": "crypto", "COINBASE": "crypto", "BYBIT": "crypto",
        "FOREX": "forex",
        "NSE": "india", "BSE": "india",
        "LSE": "uk",
        "TSX": "canada",
        "ASX": "australia",
        "XETR": "germany", "FWB": "germany",
    }
    return mapping.get(exchange.upper(), "america")


def _ta_interval(interval: str):
    from tradingview_ta import Interval
    iv_attr = TV_TA_INTERVALS.get(interval, "INTERVAL_1_DAY")
    return getattr(Interval, iv_attr)


# ---------------------------------------------------------------------------
# MCP server
# ---------------------------------------------------------------------------

server = MCPServer("tradingview-mcp")


@server.tool(description=(
    "Get a full technical analysis summary for a single symbol including "
    "oscillator and moving average signals (BUY/SELL/NEUTRAL counts) "
    "and all raw indicator values such as RSI, MACD, EMA, Bollinger Bands."
))
def get_analysis(
    symbol: str,
    exchange: str,
    screener: str = "america",
    interval: str = "1d",
) -> dict:
    """
    symbol:   Ticker, e.g. AAPL or BTCUSDT.P
    exchange: Exchange, e.g. NASDAQ or BINANCE
    screener: Region — america | crypto | forex | india | uk | ...
    interval: Timeframe — 1m 5m 15m 30m 1h 2h 4h 1d 1W 1M
    """
    from tradingview_ta import TA_Handler
    handler = TA_Handler(
        symbol=symbol.upper(),
        screener=screener,
        exchange=exchange.upper(),
        interval=_ta_interval(interval),
    )
    a = handler.get_analysis()
    return {
        "symbol":   symbol.upper(),
        "exchange": exchange.upper(),
        "interval": interval,
        "summary": {
            "recommendation": a.summary["RECOMMENDATION"],
            "buy":     a.summary["BUY"],
            "sell":    a.summary["SELL"],
            "neutral": a.summary["NEUTRAL"],
        },
        "oscillators": {
            "recommendation": a.oscillators["RECOMMENDATION"],
            "buy":     a.oscillators["BUY"],
            "sell":    a.oscillators["SELL"],
            "neutral": a.oscillators["NEUTRAL"],
        },
        "moving_averages": {
            "recommendation": a.moving_averages["RECOMMENDATION"],
            "buy":     a.moving_averages["BUY"],
            "sell":    a.moving_averages["SELL"],
            "neutral": a.moving_averages["NEUTRAL"],
        },
        "indicators": a.indicators,
    }


@server.tool(description=(
    "Return raw TradingView indicator values for a symbol. "
    "Optionally filter to a specific subset of indicator names such as "
    "['RSI', 'MACD.macd', 'EMA20', 'SMA50', 'BB.upper']."
))
def get_indicators(
    symbol: str,
    exchange: str,
    screener: str = "america",
    interval: str = "1d",
    indicator_names: Optional[list] = None,
) -> dict:
    from tradingview_ta import TA_Handler
    handler = TA_Handler(
        symbol=symbol.upper(),
        screener=screener,
        exchange=exchange.upper(),
        interval=_ta_interval(interval),
    )
    a = handler.get_analysis()
    indicators = a.indicators
    if indicator_names:
        indicators = {k: v for k, v in indicators.items() if k in indicator_names}
    return {
        "symbol":     symbol.upper(),
        "exchange":   exchange.upper(),
        "interval":   interval,
        "indicators": indicators,
    }


@server.tool(description=(
    "Fetch OHLCV (open, high, low, close, volume) historical bars for a symbol. "
    "Requires tvDatafeed: pip install git+https://github.com/StreamAlpha/tvdatafeed.git"
))
def get_historical_data(
    symbol: str,
    exchange: str,
    interval: str = "1d",
    n_bars: int = 100,
) -> dict:
    try:
        from tvDatafeed import TvDatafeed, Interval as TvInterval
    except ImportError:
        return {
            "error": (
                "tvDatafeed is not installed. Install it with:\n"
                "  .venv/bin/pip install git+https://github.com/StreamAlpha/tvdatafeed.git"
            )
        }
    iv_attr = TV_FEED_INTERVALS.get(interval, "in_daily")
    iv = getattr(TvInterval, iv_attr)
    tv = TvDatafeed()
    df = tv.get_hist(symbol=symbol.upper(), exchange=exchange.upper(),
                     interval=iv, n_bars=n_bars)
    if df is None or df.empty:
        return {"symbol": symbol.upper(), "exchange": exchange.upper(),
                "interval": interval, "bars": []}
    df = df.reset_index()
    if "datetime" in df.columns:
        df = df.rename(columns={"datetime": "time"})
    records = df.to_dict(orient="records")
    for r in records:
        if hasattr(r.get("time"), "isoformat"):
            r["time"] = r["time"].isoformat()
    return {
        "symbol":   symbol.upper(),
        "exchange": exchange.upper(),
        "interval": interval,
        "n_bars":   len(records),
        "bars":     records,
    }


@server.tool(description=(
    "Scan exchanges for symbols with strong BUY signals. "
    "Returns symbols ranked by buy-signal count, filtered by min_buy_signals threshold."
))
def scan_market(
    exchanges: list,
    screener: str = "crypto",
    interval: str = "1d",
    min_buy_signals: int = 5,
) -> dict:
    from tradingview_ta import get_multiple_analysis, Interval
    iv_attr = TV_TA_INTERVALS.get(interval, "INTERVAL_1_DAY")
    iv = getattr(Interval, iv_attr)

    _defaults = {
        "crypto":  ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
                    "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT",
                    "BTCUSDT.P", "ETHUSDT.P"],
        "forex":   ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD",
                    "USDCHF", "NZDUSD", "EURGBP", "EURJPY", "GBPJPY"],
        "america": ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META",
                    "TSLA", "JPM", "V", "WMT"],
    }
    symbols_for_screener = _defaults.get(screener, _defaults["america"])

    results = []
    for exchange in exchanges:
        try:
            pairs = [f"{exchange.upper()}:{s}" for s in symbols_for_screener]
            analysis_dict = get_multiple_analysis(
                screener=screener, interval=iv, symbols=pairs
            )
            for sym, a in (analysis_dict or {}).items():
                if a and a.summary["BUY"] >= min_buy_signals:
                    results.append({
                        "symbol":         sym,
                        "recommendation": a.summary["RECOMMENDATION"],
                        "buy":            a.summary["BUY"],
                        "sell":           a.summary["SELL"],
                        "neutral":        a.summary["NEUTRAL"],
                    })
        except Exception as exc:
            results.append({"exchange": exchange, "error": str(exc)})

    results.sort(key=lambda x: x.get("buy", 0), reverse=True)
    return {
        "screener":         screener,
        "interval":         interval,
        "min_buy_signals":  min_buy_signals,
        "count":            len([r for r in results if "buy" in r]),
        "results":          results,
    }


@server.tool(description=(
    "Quick price + key indicator snapshot for multiple symbols at once. "
    "Pass symbols as 'EXCHANGE:SYMBOL', e.g. ['NASDAQ:AAPL', 'BINANCE:BTCUSDT.P']. "
    "Returns close, RSI, MACD, EMA20, SMA50, SMA200 and overall recommendation."
))
def get_price_overview(symbols: list) -> dict:
    from tradingview_ta import TA_Handler, Interval
    iv = Interval.INTERVAL_1_DAY
    results = {}
    for entry in symbols:
        try:
            parts = entry.upper().split(":")
            if len(parts) != 2:
                results[entry] = {"error": "Use 'EXCHANGE:SYMBOL' format"}
                continue
            exchange, symbol = parts
            screener = _screener_for_exchange(exchange)
            handler = TA_Handler(symbol=symbol, screener=screener,
                                 exchange=exchange, interval=iv)
            a = handler.get_analysis()
            ind = a.indicators
            results[entry] = {
                "recommendation": a.summary["RECOMMENDATION"],
                "close":   ind.get("close"),
                "open":    ind.get("open"),
                "high":    ind.get("high"),
                "low":     ind.get("low"),
                "volume":  ind.get("volume"),
                "RSI":     ind.get("RSI"),
                "MACD":    ind.get("MACD.macd"),
                "EMA_20":  ind.get("EMA20"),
                "SMA_50":  ind.get("SMA50"),
                "SMA_200": ind.get("SMA200"),
            }
        except Exception as exc:
            results[entry] = {"error": str(exc)}
    return {"symbols": results}


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    asyncio.run(server.run_stdio_async())

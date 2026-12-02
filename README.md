# TradingView MCP Server

An MCP (Model Context Protocol) server that connects **Claude** to TradingView market data, technical analysis, and screening tools — with no API key required.

---

## Tools Exposed to Claude

| Tool | Description |
|------|-------------|
| `get_analysis` | Full TA summary for a symbol (BUY/SELL/NEUTRAL counts, oscillators, MAs) |
| `get_indicators` | Raw indicator values (RSI, MACD, EMA, Bollinger Bands, etc.) |
| `get_historical_data` | OHLCV historical bars (up to ~5000 bars per call) |
| `scan_market` | Scan exchanges for symbols with strong BUY signals |
| `get_price_overview` | Quick price + key indicator snapshot for multiple symbols |

---

## Quick Setup

### 1. Install dependencies

```bash
cd ~/Desktop/TradingView_MCP
pip3 install -r requirements.txt
```

### 2. Test the server locally

```bash
python3 server.py
```

It will wait for MCP stdio input — Ctrl+C to exit.

### 3. Add to Claude Code

Add the following to `~/.claude/settings.json` (inside the `"mcpServers"` key):

```json
"tradingview": {
  "command": "python3",
  "args": ["/Users/syedmuhammadalihassangillani/Desktop/TradingView_MCP/server.py"]
}
```

Or run this one-liner to install it:

```bash
claude mcp add tradingview python3 /Users/syedmuhammadalihassangillani/Desktop/TradingView_MCP/server.py
```

Then restart Claude Code. The five tools will appear automatically.

---

## Example Prompts (once connected)

- *"What's the technical analysis for AAPL on the daily chart?"*
- *"Get the RSI and MACD for BTCUSDT on Binance, 4-hour timeframe."*
- *"Show me the last 200 daily candles for TSLA on NASDAQ."*
- *"Scan NASDAQ and NYSE for stocks with the most BUY signals right now."*
- *"Give me a price overview for AAPL, MSFT, GOOGL, and NVDA."*

---

## Supported Intervals

`1m` `5m` `15m` `30m` `1h` `2h` `4h` `1d` `1W` `1M`

## Supported Screeners

`america` `crypto` `forex` `india` `uk` `canada` `australia` `germany` (and more)

---

## Notes

- Uses **[tradingview-ta](https://github.com/brian-the-dev/python-tradingview-ta)** for technical analysis data.
- Uses **[tvDatafeed](https://github.com/StreamAlpha/tvdatafeed)** for historical OHLCV data.
- No TradingView account or API key is needed for basic data.
- For premium/extended data, tvDatafeed supports optional username/password login.

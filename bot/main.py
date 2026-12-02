"""
Main bot loop.

Architecture:
  ┌─────────────────────────────────────────┐
  │  asyncio event loop                      │
  │                                          │
  │  ┌──────────────────┐                   │
  │  │ Binance WebSocket │  → closed 5M      │
  │  │ (fstream)         │    candles        │
  │  └──────────────────┘       │            │
  │                             ▼            │
  │                    on_candle_close()     │
  │                      - swing detect     │
  │                      - grab detect      │
  │                      - CHoCH detect     │
  │                      - state machine    │
  │                      - Telegram alert   │
  │                                          │
  │  ┌──────────────────┐                   │
  │  │ HTF bias poller   │ every 5 min      │
  │  │ (TradingView TA)  │ → bias dict      │
  │  └──────────────────┘                   │
  └─────────────────────────────────────────┘
"""

import asyncio
import json
import time
import requests
from datetime import datetime, timezone
from collections import deque

import websockets

from bot.config   import (SYMBOL, CANDLE_BUFFER, HTF_POLL_SECS, SESSIONS)
from bot.htf_bias import fetch_bias
from bot.detector import find_swings, detect_liquidity_grab, detect_choch, estimate_sl
from bot.state    import BotState
import bot.telegram_client as tg


# ── Globals shared between tasks ────────────────────────────────────────────

candles: deque[dict] = deque(maxlen=CANDLE_BUFFER)
bias:    dict        = {"direction": "NEUTRAL"}
state:   BotState    = BotState()
last_heartbeat: float = 0.0

WS_URL       = f"wss://fstream.binance.com/ws/{SYMBOL.lower()}@kline_5m"
REST_URL     = (
    f"https://fapi.binance.com/fapi/v1/klines"
    f"?symbol={SYMBOL}&interval=5m&limit={CANDLE_BUFFER}"
)


# ── Session helpers ──────────────────────────────────────────────────────────

def current_session() -> str | None:
    hour = datetime.now(timezone.utc).hour
    for name, (start, end) in SESSIONS.items():
        if start <= hour < end:
            return name
    return None


def in_killzone() -> bool:
    return current_session() is not None


def log(msg: str):
    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
    print(f"[{ts}] {msg}")


# ── Candle helpers ───────────────────────────────────────────────────────────

def parse_rest_candle(raw: list) -> dict:
    return {
        "time":  int(raw[0]),
        "open":  float(raw[1]),
        "high":  float(raw[2]),
        "low":   float(raw[3]),
        "close": float(raw[4]),
        "vol":   float(raw[5]),
    }


def parse_ws_candle(k: dict) -> dict:
    return {
        "time":  int(k["t"]),
        "open":  float(k["o"]),
        "high":  float(k["h"]),
        "low":   float(k["l"]),
        "close": float(k["c"]),
        "vol":   float(k["v"]),
    }


def load_historical_candles():
    """Seed candle buffer with historical 5M data from Binance REST."""
    log("Loading historical 5M candles from Binance…")
    try:
        resp = requests.get(REST_URL, timeout=15)
        resp.raise_for_status()
        for row in resp.json():
            candles.append(parse_rest_candle(row))
        log(f"Loaded {len(candles)} historical candles.")
    except Exception as e:
        log(f"ERROR loading historical candles: {e}")


# ── Core signal processing ────────────────────────────────────────────────────

def on_candle_close(candle: dict):
    """Called every time a 5M candle closes. Runs the full detection pipeline."""
    global state

    candles.append(candle)
    candle_list = list(candles)
    current_idx = len(candle_list) - 1
    close  = candle["close"]
    session = current_session()

    # ── State maintenance ────────────────────────────────────────────────────
    state.check_cooldown()
    state.invalidate_if_htf_breaks(bias["direction"])

    # ── Stage 1: HTF aligned → alert ────────────────────────────────────────
    direction = bias["direction"]
    if direction != "NEUTRAL" and in_killzone():
        if state.can_alert_htf(direction):
            log(f"Stage 1: HTF aligned → {direction}")
            tg.alert_htf_aligned(direction, bias, close)
            state.mark_htf_alerted(direction, bias.copy())

    # ── Stage 2: Liquidity grab → alert ─────────────────────────────────────
    if state.stage == 1:
        swings = find_swings(candle_list)
        grab   = detect_liquidity_grab(candle, swings, current_idx)
        if grab and state.can_alert_grab(grab):
            log(f"Stage 2: Liquidity grab → {grab['direction']} "
                f"swept ${grab['swept_level']:,.2f}")
            tg.alert_liquidity_grab(
                direction    = state.direction,
                swept_level  = grab["swept_level"],
                price        = close,
                session      = session or "Off-session",
            )
            state.mark_grab_alerted(grab)

    # ── Stage 3: CHoCH confirmed → alert ────────────────────────────────────
    if state.stage == 2:
        swings = find_swings(candle_list)
        choch  = detect_choch(candle, current_idx, state.grab, swings)
        if choch and state.can_alert_choch(choch):
            sl = estimate_sl(candle_list, choch)
            # Fetch fresh RSI from 5M
            try:
                from tradingview_ta import TA_Handler, Interval
                h = TA_Handler(symbol="BTCUSDT.P", screener="crypto",
                               exchange="BINANCE", interval=Interval.INTERVAL_5_MINUTES)
                rsi = h.get_analysis().indicators.get("RSI")
            except Exception:
                rsi = None

            log(f"Stage 3: CHoCH confirmed → {choch['direction']} "
                f"level ${choch['choch_level']:,.2f}")
            tg.alert_choch(
                direction    = choch["direction"],
                choch_level  = choch["choch_level"],
                price        = close,
                swept_level  = choch["swept_level"],
                session      = session or "Off-session",
                rsi          = rsi,
                sl_estimate  = sl,
            )
            state.mark_choch_alerted(choch)


# ── HTF bias polling task ─────────────────────────────────────────────────────

async def htf_poll_task():
    global bias
    while True:
        try:
            log("Refreshing HTF bias…")
            bias = fetch_bias()
            log(f"HTF bias → {bias['direction']}  "
                f"(W:{bias['weekly_dir']} D:{bias['daily_dir']} "
                f"votes:{bias['htf_votes']})")
        except Exception as e:
            log(f"HTF poll error: {e}")
        await asyncio.sleep(HTF_POLL_SECS)


# ── Heartbeat task (every 4 hours) ──────────────────────────────────────────

async def heartbeat_task():
    await asyncio.sleep(60)   # initial delay
    while True:
        price = candles[-1]["close"] if candles else 0.0
        tg.alert_heartbeat(price, bias.get("direction", "?"), current_session())
        log("Heartbeat sent.")
        await asyncio.sleep(4 * 3600)


# ── WebSocket listener ──────────────────────────────────────────────────────

async def ws_task():
    reconnect_delay = 5
    while True:
        try:
            log(f"Connecting to Binance WebSocket: {WS_URL}")
            async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=30) as ws:
                log("WebSocket connected ✅")
                reconnect_delay = 5
                async for raw_msg in ws:
                    try:
                        msg = json.loads(raw_msg)
                        k   = msg.get("k", {})
                        if k.get("x"):   # candle is CLOSED
                            candle = parse_ws_candle(k)
                            ts = datetime.fromtimestamp(
                                candle["time"] / 1000, tz=timezone.utc
                            ).strftime("%H:%M")
                            log(f"Candle closed {ts} | C:{candle['close']:,.1f} "
                                f"H:{candle['high']:,.1f} L:{candle['low']:,.1f} "
                                f"| Session:{current_session() or '—'} "
                                f"| State:{state}")
                            on_candle_close(candle)
                    except Exception as e:
                        log(f"Message parse error: {e}")

        except (websockets.ConnectionClosed, OSError) as e:
            log(f"WebSocket disconnected: {e}. Reconnecting in {reconnect_delay}s…")
            await asyncio.sleep(reconnect_delay)
            reconnect_delay = min(reconnect_delay * 2, 60)
        except Exception as e:
            log(f"Unexpected WS error: {e}. Reconnecting in {reconnect_delay}s…")
            await asyncio.sleep(reconnect_delay)


# ── Entry point ──────────────────────────────────────────────────────────────

async def run():
    # Load history first (synchronous, so candles are ready before WS fires)
    load_historical_candles()

    # Initial HTF bias fetch
    log("Fetching initial HTF bias…")
    try:
        bias.update(fetch_bias())
        log(f"Initial bias: {bias['direction']}")
    except Exception as e:
        log(f"Initial bias error: {e}")

    # Announce bot start
    price = candles[-1]["close"] if candles else 0.0
    tg.send(
        f"🤖 <b>Alert Bot Started</b>\n"
        f"BTCUSDT.P: <b>${price:,.2f}</b>\n"
        f"Bias: <b>{bias.get('direction', '?')}</b>\n"
        f"Watching London (08–12 UTC) + NY (13–17 UTC) sessions."
    )

    # Run all tasks concurrently
    await asyncio.gather(
        ws_task(),
        htf_poll_task(),
        heartbeat_task(),
    )

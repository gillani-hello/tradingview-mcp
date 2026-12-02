"""
Telegram alert sender.
"""
import requests
from bot.config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID


def send(message: str, silent: bool = False) -> bool:
    """Send a Telegram message. Returns True on success."""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print(f"[Telegram] NOT configured — would send:\n{message}\n")
        return False
    try:
        url  = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
        resp = requests.post(url, json={
            "chat_id":                  TELEGRAM_CHAT_ID,
            "text":                     message,
            "parse_mode":               "HTML",
            "disable_notification":     silent,
        }, timeout=10)
        if not resp.ok:
            print(f"[Telegram] Error {resp.status_code}: {resp.text}")
        return resp.ok
    except Exception as e:
        print(f"[Telegram] Exception: {e}")
        return False


# ── Alert templates ─────────────────────────────────────────────────────────

def alert_htf_aligned(direction: str, bias: dict, price: float):
    arrow = "📈" if direction == "LONG" else "📉"
    emoji = "🟢" if direction == "LONG" else "🔴"
    send(
        f"{emoji} <b>STEP 1 — HTF ALIGNED</b> {arrow}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Instrument : <b>BTCUSDT.P</b>\n"
        f"Direction  : <b>{direction}</b>\n"
        f"Price      : <b>${price:,.2f}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Weekly  → {bias['weekly']}\n"
        f"Daily   → {bias['daily']}\n"
        f"4H      → {bias['4h']}\n"
        f"1H      → {bias['1h']}\n"
        f"30M     → {bias['30m']}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"⏳ <i>Watching for liquidity grab…</i>"
    )


def alert_liquidity_grab(direction: str, swept_level: float, price: float, session: str):
    arrow = "📈" if direction == "LONG" else "📉"
    send(
        f"🎯 <b>STEP 2 — LIQUIDITY GRAB</b> {arrow}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Instrument : <b>BTCUSDT.P</b>\n"
        f"Direction  : <b>{direction}</b>\n"
        f"Session    : {session}\n"
        f"Price      : <b>${price:,.2f}</b>\n"
        f"Swept level: <b>${swept_level:,.2f}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"{'Lows swept — watching for bullish CHoCH' if direction == 'LONG' else 'Highs swept — watching for bearish CHoCH'}\n"
        f"⏳ <i>Waiting for CHoCH confirmation on 5M close…</i>"
    )


def alert_choch(direction: str, choch_level: float, price: float,
                swept_level: float, session: str,
                rsi: float | None, sl_estimate: float):
    arrow = "📈" if direction == "LONG" else "📉"
    emoji = "🚀" if direction == "LONG" else "💥"
    rsi_str = f"{rsi:.1f}" if rsi else "N/A"

    sl_pts  = abs(price - sl_estimate)
    tp1     = price + (sl_pts * 2) if direction == "LONG" else price - (sl_pts * 2)
    tp2     = price + (sl_pts * 3) if direction == "LONG" else price - (sl_pts * 3)

    send(
        f"{emoji} <b>STEP 3 — CHoCH CONFIRMED!</b> {arrow}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Instrument : <b>BTCUSDT.P</b>\n"
        f"Direction  : <b>{direction}</b>\n"
        f"Session    : {session}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Price now  : <b>${price:,.2f}</b>\n"
        f"CHoCH level: <b>${choch_level:,.2f}</b>\n"
        f"Swept level: ${swept_level:,.2f}\n"
        f"RSI (5M)   : {rsi_str}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 <b>TRADE PLAN</b>\n"
        f"SL estimate: ${sl_estimate:,.2f}  ({sl_pts:.0f} pts)\n"
        f"TP1 (2:1)  : ${tp1:,.2f}\n"
        f"TP2 (3:1)  : ${tp2:,.2f}\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"⚠️ <i>Wait for pullback to CHoCH level.\n"
        f"Look for hammer/engulfing on 5M + 15M confirm.\n"
        f"Place SL below/above post-CHoCH swing.</i>"
    )


def alert_session_start(session: str, bias_direction: str, price: float):
    send(
        f"⏰ <b>{session.upper()} SESSION OPEN</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"BTCUSDT.P  : <b>${price:,.2f}</b>\n"
        f"Bias       : <b>{bias_direction}</b>\n"
        f"━━━━━━━━━━━━━━━━━━━━━\n"
        f"Bot is watching for setups 👀",
        silent=True
    )


def alert_heartbeat(price: float, bias: str, session: str | None):
    sess = session or "Off-session"
    send(
        f"💓 <b>Bot alive</b> | {sess}\n"
        f"BTCUSDT.P: <b>${price:,.2f}</b> | Bias: {bias}",
        silent=True
    )

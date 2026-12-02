"""
Pre-Trade Checklist — BTCUSDT.P
Liquidity Grab Trap Strategy
Run before every London / NY session.
"""

import sys
import json
from datetime import datetime, timezone
from tradingview_ta import TA_Handler, Interval

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

SYMBOL   = "BTCUSDT.P"
EXCHANGE = "BINANCE"
SCREENER = "crypto"

SESSIONS = {
    "London": {"start": 8,  "end": 12},   # 08:00–12:00 UTC
    "New York": {"start": 13, "end": 17},  # 13:00–17:00 UTC
}

INTERVALS = {
    "Weekly":  Interval.INTERVAL_1_WEEK,
    "Daily":   Interval.INTERVAL_1_DAY,
    "4H":      Interval.INTERVAL_4_HOURS,
    "1H":      Interval.INTERVAL_1_HOUR,
    "30M":     Interval.INTERVAL_30_MINUTES,
    "5M":      Interval.INTERVAL_5_MINUTES,
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
WHITE  = "\033[97m"
DIM    = "\033[2m"

def c(text, color): return f"{color}{text}{RESET}"
def header(text):   print(f"\n{BOLD}{CYAN}{'─'*58}{RESET}\n{BOLD}{CYAN}  {text}{RESET}\n{BOLD}{CYAN}{'─'*58}{RESET}")
def section(text):  print(f"\n{BOLD}{WHITE}▶ {text}{RESET}")
def ok(text):       print(f"  {GREEN}✅  {text}{RESET}")
def warn(text):     print(f"  {YELLOW}⚠️   {text}{RESET}")
def bad(text):      print(f"  {RED}❌  {text}{RESET}")
def info(text):     print(f"  {DIM}    {text}{RESET}")

def get_analysis(interval_obj, label):
    try:
        h = TA_Handler(symbol=SYMBOL, screener=SCREENER,
                       exchange=EXCHANGE, interval=interval_obj)
        a = h.get_analysis()
        return a
    except Exception as e:
        print(f"  {RED}Error fetching {label}: {e}{RESET}")
        return None

def rec_emoji(rec):
    mapping = {
        "STRONG_BUY":  ("🟢 STRONG BUY",  GREEN),
        "BUY":         ("🟢 BUY",          GREEN),
        "NEUTRAL":     ("🟡 NEUTRAL",      YELLOW),
        "SELL":        ("🔴 SELL",         RED),
        "STRONG_SELL": ("🔴 STRONG SELL",  RED),
    }
    label, color = mapping.get(rec, (rec, WHITE))
    return c(label, color)

def rsi_label(rsi):
    if rsi is None:   return c("N/A", DIM)
    if rsi >= 70:     return c(f"{rsi:.1f} — Overbought 🔴", RED)
    if rsi <= 30:     return c(f"{rsi:.1f} — Oversold 🟢", GREEN)
    return c(f"{rsi:.1f} — Neutral", YELLOW)

def session_check():
    now_utc = datetime.now(timezone.utc)
    hour = now_utc.hour
    active = []
    for name, s in SESSIONS.items():
        if s["start"] <= hour < s["end"]:
            active.append(name)
    return now_utc, active

def bias_from_rec(rec):
    if "BUY"  in rec: return "BULLISH"
    if "SELL" in rec: return "BEARISH"
    return "NEUTRAL"

def price_vs_ma(close, ma, name):
    if ma is None: return
    pct = ((close - ma) / ma) * 100
    if close > ma:
        ok(f"Price above {name} ({ma:,.0f}) — +{pct:.1f}%")
    else:
        warn(f"Price below {name} ({ma:,.0f}) — {pct:.1f}%")

# ---------------------------------------------------------------------------
# Main checklist
# ---------------------------------------------------------------------------

def run_checklist():
    header(f"PRE-TRADE CHECKLIST  |  {SYMBOL}")

    # ── 1. Session ──────────────────────────────────────────────────────────
    section("1. SESSION CHECK")
    now_utc, active_sessions = session_check()
    print(f"  {DIM}UTC Time: {now_utc.strftime('%Y-%m-%d  %H:%M')}{RESET}")
    if active_sessions:
        ok(f"Inside session: {', '.join(active_sessions)}")
    else:
        warn("Outside London & NY killzones — consider waiting")
        warn("London: 08–12 UTC  |  New York: 13–17 UTC")

    # ── 2. Fetch all timeframes ──────────────────────────────────────────────
    section("2. FETCHING MULTI-TIMEFRAME DATA …")
    data = {}
    for label, iv in INTERVALS.items():
        print(f"  {DIM}Fetching {label}…{RESET}", end="\r")
        data[label] = get_analysis(iv, label)
    print(" " * 40, end="\r")

    # ── 3. Weekly bias ──────────────────────────────────────────────────────
    section("3. WEEKLY BIAS")
    w = data["Weekly"]
    if w:
        ind = w.indicators
        print(f"  Recommendation : {rec_emoji(w.summary['RECOMMENDATION'])}")
        print(f"  Buy / Sell     : {c(str(w.summary['BUY']), GREEN)} buy  |  {c(str(w.summary['SELL']), RED)} sell")
        print(f"  Close          : ${ind.get('close', 0):,.2f}")
        weekly_bias = bias_from_rec(w.summary["RECOMMENDATION"])
        if weekly_bias == "BULLISH":
            ok("Weekly trend is BULLISH — favour long setups")
        elif weekly_bias == "BEARISH":
            warn("Weekly trend is BEARISH — favour short setups")
        else:
            warn("Weekly is NEUTRAL — be selective, wait for clarity")

    # ── 4. Daily bias ───────────────────────────────────────────────────────
    section("4. DAILY BIAS  (Previous candle H/L + current position)")
    d = data["Daily"]
    if d:
        ind = d.indicators
        close   = ind.get("close",  0)
        high    = ind.get("high",   0)
        low     = ind.get("low",    0)
        open_p  = ind.get("open",   0)
        ema20   = ind.get("EMA20",  None)
        sma50   = ind.get("SMA50",  None)
        sma200  = ind.get("SMA200", None)
        vwma    = ind.get("VWMA",   None)
        bb_up   = ind.get("BB.upper",  None)
        bb_lo   = ind.get("BB.lower",  None)

        daily_change = ((close - open_p) / open_p * 100) if open_p else 0
        candle_color = "🟢 GREEN" if close >= open_p else "🔴 RED"

        print(f"  Current candle : {c(candle_change := candle_color, GREEN if close >= open_p else RED)}  ({daily_change:+.2f}%)")
        print(f"  Close          : ${close:,.2f}")
        print(f"  Day High       : ${high:,.2f}")
        print(f"  Day Low        : ${low:,.2f}")
        print(f"  Day Open       : ${open_p:,.2f}")

        print()
        print(f"  {BOLD}Key MAs (Daily):{RESET}")
        price_vs_ma(close, ema20,  "EMA 20 ")
        price_vs_ma(close, sma50,  "SMA 50 ")
        price_vs_ma(close, sma200, "SMA 200")
        price_vs_ma(close, vwma,   "VWMA   ")

        if bb_up and bb_lo:
            bb_pct = ((close - bb_lo) / (bb_up - bb_lo)) * 100 if bb_up != bb_lo else 50
            print(f"\n  Bollinger Band position : {bb_pct:.0f}% of band")
            if bb_pct >= 85:
                warn(f"  Near BB upper (${bb_up:,.0f}) — extended, watch for reversal")
            elif bb_pct <= 15:
                ok(f"  Near BB lower (${bb_lo:,.0f}) — potential support")

        daily_rec = d.summary["RECOMMENDATION"]
        daily_bias = bias_from_rec(daily_rec)
        print(f"\n  Daily signal   : {rec_emoji(daily_rec)}")

        if weekly_bias == daily_bias and daily_bias != "NEUTRAL":
            ok(f"Weekly + Daily aligned → {daily_bias} bias confirmed")
        elif weekly_bias != daily_bias:
            warn(f"Weekly ({weekly_bias}) vs Daily ({daily_bias}) conflict — higher caution")

    # ── 5. Structure: 4H → 1H → 30M ────────────────────────────────────────
    section("5. STRUCTURE ALIGNMENT  (4H → 1H → 30M)")
    bias_votes = []
    for tf in ["4H", "1H", "30M"]:
        a = data[tf]
        if not a: continue
        rec  = a.summary["RECOMMENDATION"]
        buy  = a.summary["BUY"]
        sell = a.summary["SELL"]
        rsi  = a.indicators.get("RSI")
        bias_votes.append(bias_from_rec(rec))
        print(f"  {tf:>3}  {rec_emoji(rec):40}  RSI: {rsi_label(rsi)}   Buy:{buy} / Sell:{sell}")

    bullish_votes = bias_votes.count("BULLISH")
    bearish_votes = bias_votes.count("BEARISH")
    print()
    if bullish_votes == 3:
        ok("All 3 timeframes BULLISH — strong long bias")
    elif bearish_votes == 3:
        warn("All 3 timeframes BEARISH — strong short bias")
    elif bullish_votes >= 2:
        ok(f"Majority BULLISH ({bullish_votes}/3) — lean long")
    elif bearish_votes >= 2:
        warn(f"Majority BEARISH ({bearish_votes}/3) — lean short")
    else:
        warn("Mixed signals — wait for 5M setup to clarify direction")

    # ── 6. 5M setup check ──────────────────────────────────────────────────
    section("6. 5M SETUP CHECK")
    m5 = data["5M"]
    if m5:
        ind   = m5.indicators
        rsi5  = ind.get("RSI")
        macd  = ind.get("MACD.macd")
        sig   = ind.get("MACD.signal")
        mom   = ind.get("Mom")
        ao    = ind.get("AO")
        close5 = ind.get("close", 0)
        rec5  = m5.summary["RECOMMENDATION"]

        print(f"  5M signal  : {rec_emoji(rec5)}")
        print(f"  RSI (5M)   : {rsi_label(rsi5)}")

        if macd is not None and sig is not None:
            if macd > sig:
                ok(f"MACD above signal ({macd:+.1f} > {sig:+.1f}) — bullish momentum")
            else:
                warn(f"MACD below signal ({macd:+.1f} < {sig:+.1f}) — bearish momentum")

        if mom is not None:
            if mom > 0:
                ok(f"Momentum positive ({mom:+.1f})")
            else:
                warn(f"Momentum negative ({mom:+.1f})")

        if ao is not None:
            if ao > 0:
                ok(f"Awesome Oscillator positive ({ao:+.1f})")
            else:
                warn(f"Awesome Oscillator negative ({ao:+.1f})")

    # ── 7. CHoCH / BOS readiness checklist ─────────────────────────────────
    section("7. SETUP READINESS CHECKLIST  (manual confirmation required)")
    checks = [
        ("Inside London or NY killzone",              bool(active_sessions)),
        ("Weekly + Daily bias aligned",               weekly_bias == daily_bias and daily_bias != "NEUTRAL"),
        ("2 of 3 HTF (4H/1H/30M) confirm direction", max(bullish_votes, bearish_votes) >= 2),
        ("Previous daily H/L identified & marked",    None),  # manual
        ("Liquidity pools marked on 4H/1H/30M",       None),  # manual
        ("Waiting for liquidity grab (sweep)",         None),  # manual
        ("CHoCH confirmed on 5M (candle close)",       None),  # manual
        ("15M candle confirms direction (engulfing/hammer)", None),  # manual
        ("Pullback forming after CHoCH",               None),  # manual
        ("SL placed below/above post-CHoCH swing",     None),  # manual
        ("R:R checked (minimum 2:1)",                  None),  # manual
    ]

    print()
    for label, auto in checks:
        if auto is True:
            ok(label)
        elif auto is False:
            bad(label)
        else:
            print(f"  {YELLOW}☐{RESET}  {label}")

    # ── 8. Trend continuation reminder ─────────────────────────────────────
    section("8. IF CHoCH FAILS — TREND CONTINUATION RULE")
    print(f"  {DIM}1. Wait for clean BOS on 5M (break of swing high/low with body close){RESET}")
    print(f"  {DIM}2. Let price pull back to retest the broken level{RESET}")
    print(f"  {DIM}3. Entry trigger: hammer or engulfing on retest candle close (5M){RESET}")
    print(f"  {DIM}4. SL: just beyond the retest candle wick{RESET}")
    print(f"  {DIM}5. TP: next liquidity pool in trend direction{RESET}")
    print(f"  {DIM}6. If clean retest doesn't form → SKIP the trade{RESET}")

    # ── 9. Final verdict ───────────────────────────────────────────────────
    section("9. OVERALL VERDICT")
    data_scores = {
        "session":   1 if active_sessions else 0,
        "alignment": 1 if (weekly_bias == daily_bias and daily_bias != "NEUTRAL") else 0,
        "htf_agree": 1 if max(bullish_votes, bearish_votes) >= 2 else 0,
    }
    score = sum(data_scores.values())

    direction = "LONG 📈" if (bullish_votes >= 2 or (weekly_bias == "BULLISH" and daily_bias == "BULLISH")) else \
                "SHORT 📉" if (bearish_votes >= 2 or (weekly_bias == "BEARISH" and daily_bias == "BEARISH")) else \
                "UNCLEAR — wait"

    if score == 3:
        ok(f"All conditions met — look for setup  |  Direction: {c(direction, BOLD)}")
    elif score == 2:
        warn(f"Partial alignment ({score}/3) — be selective  |  Direction: {c(direction, BOLD)}")
    else:
        bad(f"Conditions not met ({score}/3) — consider sitting out this session")

    print(f"\n  {DIM}Price now: ${data['5M'].indicators.get('close', 0):,.2f}  |  Checked at {now_utc.strftime('%H:%M UTC')}{RESET}")
    print(f"\n{BOLD}{CYAN}{'─'*58}{RESET}\n")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    run_checklist()

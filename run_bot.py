"""
Entry point — run this to start the alert bot.

Usage:
    python run_bot.py
"""
import asyncio
import sys
import os

# Ensure we can import from the project root
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

from bot.config import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID


def check_config():
    errors = []
    if not TELEGRAM_TOKEN:
        errors.append("  ❌  TELEGRAM_TOKEN missing — run: python setup_telegram.py")
    if not TELEGRAM_CHAT_ID:
        errors.append("  ❌  TELEGRAM_CHAT_ID missing — run: python setup_telegram.py")
    if errors:
        print("\n⚠️  Bot not configured:\n")
        for e in errors:
            print(e)
        print("\nRun setup first:\n  python setup_telegram.py\n")
        sys.exit(1)


if __name__ == "__main__":
    check_config()

    print("""
╔══════════════════════════════════════════════╗
║     BTCUSDT.P  ALERT BOT  —  Starting...     ║
║                                              ║
║  Sessions:  London 08-12 UTC                 ║
║             New York 13-17 UTC               ║
║                                              ║
║  Alerts:  Step 1 → HTF aligned               ║
║           Step 2 → Liquidity grab            ║
║           Step 3 → CHoCH confirmed           ║
║                                              ║
║  Press Ctrl+C to stop                        ║
╚══════════════════════════════════════════════╝
    """)

    from bot.main import run
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\n\nBot stopped. Goodbye 👋")

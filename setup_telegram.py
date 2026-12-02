"""
One-time Telegram setup wizard.
Run this once to configure your bot token and chat ID.
Saves to .env automatically.
"""
import time
import requests
import os

RESET  = "\033[0m"
BOLD   = "\033[1m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"


def p(text, color=RESET): print(f"{color}{text}{RESET}")


def main():
    p("\n" + "─" * 55, CYAN)
    p("  TELEGRAM BOT SETUP WIZARD", BOLD + CYAN)
    p("─" * 55 + "\n", CYAN)

    # ── Step 1: Get bot token ────────────────────────────────────────────────
    p("STEP 1 — Create your Telegram bot", BOLD)
    p("""
  1. Open Telegram and search for  @BotFather
  2. Send:  /newbot
  3. Choose any name  (e.g. "BTCUSDT Alert Bot")
  4. Choose a username ending in 'bot'  (e.g. btcusdt_syed_bot)
  5. BotFather will send you a token like:
     1234567890:ABCdefGHIjklMNOpqrSTUvwxYZ
    """)

    token = input("  Paste your bot token here: ").strip()
    if ":" not in token or len(token) < 20:
        p("\n  ❌ That doesn't look like a valid token. Exiting.", YELLOW)
        return

    # Validate token
    resp = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10)
    if not resp.ok:
        p(f"\n  ❌ Token rejected by Telegram: {resp.text}", YELLOW)
        return

    bot_info = resp.json()["result"]
    p(f"\n  ✅ Bot verified: @{bot_info['username']} ({bot_info['first_name']})", GREEN)

    # ── Step 2: Get chat ID ──────────────────────────────────────────────────
    p("\nSTEP 2 — Get your Chat ID", BOLD)
    p(f"""
  1. Open Telegram
  2. Search for your bot:  @{bot_info['username']}
  3. Send it any message (e.g. "hello")
  4. Come back here and press Enter
    """)
    input("  Press Enter after you've messaged your bot… ")

    # Poll for updates to get chat ID
    p("  Fetching your chat ID…", YELLOW)
    chat_id = None
    for attempt in range(10):
        time.sleep(1)
        resp = requests.get(
            f"https://api.telegram.org/bot{token}/getUpdates",
            timeout=10
        )
        if resp.ok:
            updates = resp.json().get("result", [])
            if updates:
                msg = updates[-1].get("message", {})
                chat_id = str(msg.get("chat", {}).get("id", ""))
                if chat_id:
                    break
        p(f"  Waiting… ({attempt + 1}/10)", YELLOW)

    if not chat_id:
        p("\n  ❌ Could not get chat ID. Did you send a message to the bot?", YELLOW)
        p("  Try running this script again after messaging the bot.", YELLOW)
        return

    p(f"\n  ✅ Chat ID found: {chat_id}", GREEN)

    # ── Step 3: Save to .env ─────────────────────────────────────────────────
    env_path = os.path.join(os.path.dirname(__file__), ".env")

    # Read existing .env if any
    existing = {}
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    existing[k.strip()] = v.strip()

    existing["TELEGRAM_TOKEN"]   = token
    existing["TELEGRAM_CHAT_ID"] = chat_id

    with open(env_path, "w") as f:
        for k, v in existing.items():
            f.write(f"{k}={v}\n")

    p(f"\n  ✅ Saved to .env", GREEN)

    # ── Step 4: Send test message ─────────────────────────────────────────────
    p("\nSTEP 3 — Sending test alert…", BOLD)
    test = requests.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={
            "chat_id":    chat_id,
            "text":       "🤖 <b>Bot connected!</b>\nYour BTCUSDT.P alert bot is ready.\nRun: <code>python run_bot.py</code>",
            "parse_mode": "HTML",
        },
        timeout=10
    )
    if test.ok:
        p("  ✅ Test message sent — check Telegram!", GREEN)
    else:
        p(f"  ❌ Could not send test message: {test.text}", YELLOW)

    p("\n" + "─" * 55, CYAN)
    p("  Setup complete! Start the bot with:", BOLD)
    p("  python run_bot.py", CYAN)
    p("─" * 55 + "\n", CYAN)


if __name__ == "__main__":
    main()

"""
Alert state machine.
Tracks which stage of the setup we're at and prevents duplicate alerts.

Stages:
    0 — idle (no alert sent yet)
    1 — HTF aligned alert sent
    2 — liquidity grab alert sent
    3 — CHoCH alert sent → cooldown timer started
"""
import time
from bot.config import CHOCH_COOLDOWN


class BotState:
    def __init__(self):
        self.reset()

    def reset(self):
        self.stage          = 0
        self.direction      = None      # "LONG" or "SHORT"
        self.bias_snapshot  = None      # HTF bias dict when stage 1 fired
        self.grab           = None      # liquidity grab dict
        self.choch          = None      # CHoCH dict
        self.choch_time     = None      # epoch when CHoCH fired
        self._last_htf_dir  = None      # last HTF direction (to detect flip)

    # ── Stage gates ────────────────────────────────────────────────────────

    def can_alert_htf(self, direction: str) -> bool:
        """Fire stage 1 when HTF aligns and we haven't alerted this direction."""
        if self.stage == 0:
            return True
        # HTF direction flipped — reset and allow new alert
        if self.stage >= 1 and direction != self.direction:
            print(f"[State] HTF direction flipped {self.direction}→{direction}, resetting.")
            self.reset()
            return True
        return False

    def can_alert_grab(self, grab: dict) -> bool:
        """Fire stage 2 when a grab is detected for the current bias direction."""
        if self.stage != 1:
            return False
        # Grab must be consistent with current bias
        grab_is_bullish = grab["direction"] == "BULLISH"
        want_long       = self.direction == "LONG"
        return grab_is_bullish == want_long

    def can_alert_choch(self, choch: dict) -> bool:
        """Fire stage 3 when CHoCH matches current setup direction."""
        if self.stage != 2:
            return False
        return choch["direction"] == self.direction

    # ── State transitions ───────────────────────────────────────────────────

    def mark_htf_alerted(self, direction: str, bias: dict):
        self.stage         = 1
        self.direction     = direction
        self.bias_snapshot = bias

    def mark_grab_alerted(self, grab: dict):
        self.stage = 2
        self.grab  = grab

    def mark_choch_alerted(self, choch: dict):
        self.stage      = 3
        self.choch      = choch
        self.choch_time = time.time()

    # ── Cooldown / invalidation ─────────────────────────────────────────────

    def check_cooldown(self):
        """Reset state if cooldown period elapsed after CHoCH."""
        if self.stage == 3 and self.choch_time:
            elapsed = time.time() - self.choch_time
            if elapsed > CHOCH_COOLDOWN:
                print(f"[State] CHoCH cooldown expired ({CHOCH_COOLDOWN}s). Resetting.")
                self.reset()

    def invalidate_if_htf_breaks(self, current_direction: str):
        """If HTF direction flips while waiting, reset."""
        if self.stage >= 1 and current_direction not in (self.direction, "NEUTRAL"):
            if self._last_htf_dir != current_direction:
                print(f"[State] HTF broke — resetting state.")
                self._last_htf_dir = current_direction
                self.reset()
        self._last_htf_dir = current_direction

    def __repr__(self):
        return (f"BotState(stage={self.stage}, dir={self.direction}, "
                f"grab={bool(self.grab)}, choch={bool(self.choch)})")

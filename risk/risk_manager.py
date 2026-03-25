"""
Risk Manager — The Safety Layer
Hard-coded rules that Claude's decisions must pass through.
Claude CANNOT override these. This is your financial protection.
"""
import json
import os
from datetime import datetime, date
import config


class RiskManager:
    """Validates all trade decisions before execution."""

    def __init__(self):
        self.daily_pnl = 0.0
        self.trades_today = 0
        self.kill_switch_active = False
        self.today = date.today()
        self._load_daily_state()

    def _load_daily_state(self):
        """Load today's trading state."""
        state_file = "data/daily_state.json"
        if os.path.exists(state_file):
            try:
                with open(state_file, "r") as f:
                    state = json.load(f)
                    saved_date = state.get("date", "")
                    if saved_date == str(self.today):
                        self.daily_pnl = state.get("daily_pnl", 0.0)
                        self.trades_today = state.get("trades_today", 0)
                        self.kill_switch_active = state.get("kill_switch", False)
                    else:
                        # New day, reset
                        self._reset_daily()
            except (json.JSONDecodeError, KeyError):
                self._reset_daily()
        else:
            self._reset_daily()

    def _reset_daily(self):
        """Reset daily counters."""
        self.daily_pnl = 0.0
        self.trades_today = 0
        self.kill_switch_active = False
        self._save_daily_state()

    def _save_daily_state(self):
        """Persist daily state."""
        os.makedirs("data", exist_ok=True)
        with open("data/daily_state.json", "w") as f:
            json.dump({
                "date": str(self.today),
                "daily_pnl": self.daily_pnl,
                "trades_today": self.trades_today,
                "kill_switch": self.kill_switch_active,
            }, f, indent=2)

    def check_new_day(self):
        """Reset counters if it's a new trading day."""
        if date.today() != self.today:
            self.today = date.today()
            self._reset_daily()
            print("[RISK] New trading day — counters reset")

    def validate_trade(
        self,
        decision: dict,
        available_cash: float,
        current_positions: dict,
        stock_price: float,
    ) -> tuple[bool, str]:
        """
        Validate a trading decision against all risk rules.

        Returns:
            (approved: bool, reason: str)
        """
        self.check_new_day()
        action = decision.get("action", "HOLD")

        # === KILL SWITCH ===
        if self.kill_switch_active:
            return False, "KILL SWITCH ACTIVE — no trading until tomorrow"

        # === HOLD needs no validation ===
        if action == "HOLD":
            return True, "HOLD — no action needed"

        symbol = decision.get("symbol", "")
        confidence = decision.get("confidence", 0)
        quantity = decision.get("quantity", 0)

        # === CONFIDENCE CHECK ===
        if confidence < config.MIN_CONFIDENCE:
            return False, f"Confidence too low: {confidence:.0%} < {config.MIN_CONFIDENCE:.0%}"

        # === DAILY TRADE LIMIT ===
        if self.trades_today >= config.MAX_TRADES_PER_DAY:
            return False, f"Daily trade limit reached: {self.trades_today}/{config.MAX_TRADES_PER_DAY}"

        # === DAILY LOSS LIMIT ===
        if self.daily_pnl <= -config.MAX_DAILY_LOSS:
            self.kill_switch_active = True
            self._save_daily_state()
            return False, f"KILL SWITCH TRIGGERED: daily loss ₹{abs(self.daily_pnl):.0f} > ₹{config.MAX_DAILY_LOSS}"

        # === BUY-SPECIFIC CHECKS ===
        if action == "BUY":
            # Check stock is in allowed list
            if symbol not in config.ALLOWED_STOCKS:
                return False, f"{symbol} not in allowed stock list"

            # Check quantity makes sense
            if quantity <= 0:
                return False, "Quantity must be > 0"

            # Check position size
            trade_value = stock_price * quantity
            if trade_value > config.MAX_POSITION_SIZE:
                return False, (
                    f"Position too large: ₹{trade_value:.0f} > "
                    f"₹{config.MAX_POSITION_SIZE} limit"
                )

            # Check we have enough cash
            if trade_value > available_cash:
                return False, (
                    f"Insufficient cash: need ₹{trade_value:.0f}, "
                    f"have ₹{available_cash:.0f}"
                )

            # Check max open positions
            if len(current_positions) >= config.MAX_OPEN_POSITIONS:
                if symbol not in current_positions:
                    return False, (
                        f"Max open positions reached: "
                        f"{len(current_positions)}/{config.MAX_OPEN_POSITIONS}"
                    )

            # Check total portfolio exposure
            total_invested = sum(
                pos.get("avg_price", 0) * pos.get("qty", 0)
                for pos in current_positions.values()
            )
            if total_invested + trade_value > config.MAX_PORTFOLIO_EXPOSURE:
                return False, (
                    f"Would exceed max exposure: "
                    f"₹{total_invested + trade_value:.0f} > "
                    f"₹{config.MAX_PORTFOLIO_EXPOSURE}"
                )

        # === SELL-SPECIFIC CHECKS ===
        if action == "SELL":
            if symbol not in current_positions:
                return False, f"Cannot sell {symbol}: not in portfolio"
            held_qty = current_positions[symbol].get("qty", 0)
            if quantity > held_qty:
                return False, f"Cannot sell {quantity}x {symbol}: only hold {held_qty}"

        # All checks passed
        return True, "APPROVED"

    def record_trade(self, pnl: float = 0):
        """Record a completed trade for daily tracking."""
        self.trades_today += 1
        self.daily_pnl += pnl
        self._save_daily_state()

    def get_status(self) -> dict:
        """Get current risk status for logging."""
        return {
            "trades_today": self.trades_today,
            "daily_pnl": round(self.daily_pnl, 2),
            "kill_switch": self.kill_switch_active,
            "max_daily_loss": config.MAX_DAILY_LOSS,
            "trades_remaining": config.MAX_TRADES_PER_DAY - self.trades_today,
        }

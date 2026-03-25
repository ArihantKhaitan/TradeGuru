"""
Paper Trader — Simulates trades without real money.
Mirrors the GrowwClient interface so the agent doesn't know the difference.
"""
import json
import os
from datetime import datetime
import config


class PaperTrader:
    """Simulated broker for paper trading. Same interface as GrowwClient."""

    def __init__(self):
        self.authenticated = True
        self.cash = config.STARTING_CAPITAL
        self.positions = {}  # {symbol: {qty, avg_price, timestamp}}
        self.trade_history = []
        self._load_state()
        print(f"[PAPER] ✓ Paper trader initialized with ₹{self.cash:.0f}")

    def _load_state(self):
        """Load saved portfolio state."""
        if os.path.exists(config.PORTFOLIO_PATH):
            try:
                with open(config.PORTFOLIO_PATH, "r") as f:
                    state = json.load(f)
                    self.cash = state.get("cash", config.STARTING_CAPITAL)
                    self.positions = state.get("positions", {})
            except (json.JSONDecodeError, KeyError):
                pass

    def _save_state(self):
        """Persist portfolio state to disk."""
        os.makedirs(os.path.dirname(config.PORTFOLIO_PATH), exist_ok=True)
        state = {"cash": self.cash, "positions": self.positions}
        with open(config.PORTFOLIO_PATH, "w") as f:
            json.dump(state, f, indent=2)

    def _log_trade(self, trade: dict):
        """Log a trade to the trade history file."""
        os.makedirs(os.path.dirname(config.TRADE_LOG_PATH), exist_ok=True)
        trades = []
        if os.path.exists(config.TRADE_LOG_PATH):
            try:
                with open(config.TRADE_LOG_PATH, "r") as f:
                    trades = json.load(f)
            except (json.JSONDecodeError, KeyError):
                trades = []
        trades.append(trade)
        with open(config.TRADE_LOG_PATH, "w") as f:
            json.dump(trades, f, indent=2)
        self.trade_history.append(trade)

    # Store simulated prices for paper trading
    _simulated_prices = {}

    @classmethod
    def set_simulated_price(cls, symbol: str, price: float):
        """Set a simulated price for a stock (used during paper trading cycles)."""
        cls._simulated_prices[symbol] = price

    def get_quote(self, symbol: str) -> dict | None:
        """Return simulated quote. In paper mode, we use stored prices."""
        price = self._simulated_prices.get(symbol, 100.0)
        return {
            "symbol": symbol,
            "ltp": price,
            "open": price * 0.99,
            "high": price * 1.01,
            "low": price * 0.98,
            "close": price * 0.995,
            "volume": 1000000,
            "change_pct": 0.5,
        }

    def get_historical_data(
        self, symbol: str, days: int = 30, interval: str = "1d"
    ) -> list[dict]:
        """For paper trading, return empty — the agent should use real
        historical data from a free API or cached data."""
        return []

    def get_positions(self) -> list[dict]:
        """Return current paper positions."""
        result = []
        for symbol, pos in self.positions.items():
            quote = self.get_quote(symbol)
            ltp = quote["ltp"] if quote else pos["avg_price"]
            result.append(
                {
                    "tradingSymbol": symbol,
                    "quantity": pos["qty"],
                    "averagePrice": pos["avg_price"],
                    "ltp": ltp,
                    "pnl": (ltp - pos["avg_price"]) * pos["qty"],
                }
            )
        return result

    def get_holdings(self) -> list[dict]:
        """Same as positions for paper trading."""
        return self.get_positions()

    def get_funds(self) -> dict:
        """Return available paper cash."""
        return {"availableCash": self.cash, "usedMargin": 0}

    def place_buy_order(
        self,
        symbol: str,
        quantity: int,
        price: float = 0,
        order_type: str = "MARKET",
    ) -> dict | None:
        """Simulate a buy order."""
        quote = self.get_quote(symbol)
        if not quote:
            return None

        buy_price = price if (order_type == "LIMIT" and price > 0) else quote["ltp"]
        total_cost = buy_price * quantity

        if total_cost > self.cash:
            print(
                f"[PAPER] ✗ Insufficient funds: need ₹{total_cost:.0f}, have ₹{self.cash:.0f}"
            )
            return None

        # Execute
        self.cash -= total_cost
        if symbol in self.positions:
            existing = self.positions[symbol]
            total_qty = existing["qty"] + quantity
            avg_price = (
                (existing["avg_price"] * existing["qty"]) + (buy_price * quantity)
            ) / total_qty
            self.positions[symbol] = {"qty": total_qty, "avg_price": avg_price}
        else:
            self.positions[symbol] = {
                "qty": quantity,
                "avg_price": buy_price,
                "timestamp": datetime.now().isoformat(),
            }

        trade = {
            "type": "BUY",
            "symbol": symbol,
            "quantity": quantity,
            "price": buy_price,
            "total": total_cost,
            "timestamp": datetime.now().isoformat(),
            "cash_remaining": self.cash,
        }
        self._log_trade(trade)
        self._save_state()

        print(
            f"[PAPER] ✓ BOUGHT {quantity}x {symbol} @ ₹{buy_price:.2f} "
            f"(total: ₹{total_cost:.0f}, cash left: ₹{self.cash:.0f})"
        )
        return {"orderId": f"PAPER-{datetime.now().strftime('%H%M%S')}", "status": "FILLED"}

    def place_sell_order(
        self,
        symbol: str,
        quantity: int,
        price: float = 0,
        order_type: str = "MARKET",
    ) -> dict | None:
        """Simulate a sell order."""
        if symbol not in self.positions or self.positions[symbol]["qty"] < quantity:
            print(f"[PAPER] ✗ Cannot sell {quantity}x {symbol}: insufficient holdings")
            return None

        quote = self.get_quote(symbol)
        sell_price = price if (order_type == "LIMIT" and price > 0) else quote["ltp"]
        total_proceeds = sell_price * quantity
        buy_price = self.positions[symbol]["avg_price"]
        pnl = (sell_price - buy_price) * quantity

        # Execute
        self.cash += total_proceeds
        self.positions[symbol]["qty"] -= quantity
        if self.positions[symbol]["qty"] == 0:
            del self.positions[symbol]

        trade = {
            "type": "SELL",
            "symbol": symbol,
            "quantity": quantity,
            "price": sell_price,
            "total": total_proceeds,
            "pnl": round(pnl, 2),
            "timestamp": datetime.now().isoformat(),
            "cash_remaining": self.cash,
        }
        self._log_trade(trade)
        self._save_state()

        emoji = "📈" if pnl > 0 else "📉"
        print(
            f"[PAPER] ✓ SOLD {quantity}x {symbol} @ ₹{sell_price:.2f} "
            f"{emoji} P&L: ₹{pnl:.2f} (cash: ₹{self.cash:.0f})"
        )
        return {"orderId": f"PAPER-{datetime.now().strftime('%H%M%S')}", "status": "FILLED"}

    def get_order_status(self, order_id: str) -> dict | None:
        """Paper orders are always filled instantly."""
        return {"orderId": order_id, "status": "FILLED"}

    def get_portfolio_value(self) -> float:
        """Total portfolio value (cash + holdings)."""
        holdings_value = sum(
            pos["avg_price"] * pos["qty"] for pos in self.positions.values()
        )
        return self.cash + holdings_value

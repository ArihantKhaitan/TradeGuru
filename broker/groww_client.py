"""
Groww API Client Wrapper
Handles authentication, market data, and order execution.
"""
import pyotp
from datetime import datetime, timedelta
import config


class GrowwClient:
    """Wrapper around Groww's Python SDK for the trading agent."""

    def __init__(self):
        self.groww = None
        self.authenticated = False
        self._connect()

    def _connect(self):
        """Authenticate with Groww API using API key + TOTP."""
        try:
            from growwapi import GrowwAPI

            # Generate TOTP
            totp_gen = pyotp.TOTP(config.GROWW_TOTP_SECRET)
            totp = totp_gen.now()

            # Get access token
            access_token = GrowwAPI.get_access_token(
                api_key=config.GROWW_API_KEY,
                totp=totp,
            )
            self.groww = GrowwAPI(access_token)
            self.authenticated = True
            print("[GROWW] ✓ Authenticated successfully")
        except Exception as e:
            print(f"[GROWW] ✗ Authentication failed: {e}")
            self.authenticated = False

    def get_quote(self, symbol: str) -> dict | None:
        """Get real-time quote for a stock."""
        try:
            quote = self.groww.get_quote(
                exchange="NSE",
                trading_symbol=symbol,
                segment=self.groww.SEGMENT_CASH,
            )
            return {
                "symbol": symbol,
                "ltp": quote.get("ltp", 0),  # Last traded price
                "open": quote.get("open", 0),
                "high": quote.get("high", 0),
                "low": quote.get("low", 0),
                "close": quote.get("close", 0),  # Previous close
                "volume": quote.get("volume", 0),
                "change_pct": quote.get("changePercent", 0),
            }
        except Exception as e:
            print(f"[GROWW] Error fetching quote for {symbol}: {e}")
            return None

    def get_historical_data(
        self, symbol: str, days: int = 30, interval: str = "1d"
    ) -> list[dict]:
        """Get historical OHLCV data for technical analysis."""
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            data = self.groww.get_historical_data(
                exchange="NSE",
                trading_symbol=symbol,
                segment=self.groww.SEGMENT_CASH,
                interval=interval,
                from_date=start_date.strftime("%Y-%m-%d"),
                to_date=end_date.strftime("%Y-%m-%d"),
            )
            return data if data else []
        except Exception as e:
            print(f"[GROWW] Error fetching history for {symbol}: {e}")
            return []

    def get_positions(self) -> list[dict]:
        """Get current open positions."""
        try:
            positions = self.groww.get_positions_for_user(
                segment=self.groww.SEGMENT_CASH
            )
            return positions if positions else []
        except Exception as e:
            print(f"[GROWW] Error fetching positions: {e}")
            return []

    def get_holdings(self) -> list[dict]:
        """Get current holdings (delivery stocks)."""
        try:
            holdings = self.groww.get_holdings_for_user(timeout=5)
            return holdings if holdings else []
        except Exception as e:
            print(f"[GROWW] Error fetching holdings: {e}")
            return []

    def get_funds(self) -> dict:
        """Get available funds/margin."""
        try:
            funds = self.groww.get_funds_for_user()
            return funds if funds else {}
        except Exception as e:
            print(f"[GROWW] Error fetching funds: {e}")
            return {}

    def place_buy_order(
        self,
        symbol: str,
        quantity: int,
        price: float = 0,
        order_type: str = "MARKET",
    ) -> dict | None:
        """Place a buy order."""
        try:
            order_params = {
                "exchange": "NSE",
                "trading_symbol": symbol,
                "segment": self.groww.SEGMENT_CASH,
                "transaction_type": "BUY",
                "quantity": quantity,
                "product": "CNC",  # Cash & Carry (delivery)
                "order_type": order_type,
            }
            if order_type == "LIMIT" and price > 0:
                order_params["price"] = price

            result = self.groww.place_order(**order_params)
            print(f"[GROWW] ✓ BUY order placed: {quantity}x {symbol}")
            return result
        except Exception as e:
            print(f"[GROWW] ✗ BUY order failed for {symbol}: {e}")
            return None

    def place_sell_order(
        self,
        symbol: str,
        quantity: int,
        price: float = 0,
        order_type: str = "MARKET",
    ) -> dict | None:
        """Place a sell order."""
        try:
            order_params = {
                "exchange": "NSE",
                "trading_symbol": symbol,
                "segment": self.groww.SEGMENT_CASH,
                "transaction_type": "SELL",
                "quantity": quantity,
                "product": "CNC",
                "order_type": order_type,
            }
            if order_type == "LIMIT" and price > 0:
                order_params["price"] = price

            result = self.groww.place_order(**order_params)
            print(f"[GROWW] ✓ SELL order placed: {quantity}x {symbol}")
            return result
        except Exception as e:
            print(f"[GROWW] ✗ SELL order failed for {symbol}: {e}")
            return None

    def get_order_status(self, order_id: str) -> dict | None:
        """Check status of an order."""
        try:
            return self.groww.get_order_details(order_id=order_id)
        except Exception as e:
            print(f"[GROWW] Error fetching order {order_id}: {e}")
            return None

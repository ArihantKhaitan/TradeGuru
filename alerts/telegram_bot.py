"""
Telegram Alerts
Sends trade notifications and daily summaries to your phone.
"""
import requests
import config


def send_alert(message: str):
    """Send a message to your Telegram chat."""
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        return  # Telegram not configured, skip silently

    try:
        url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": config.TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown",
        }
        requests.post(url, json=payload, timeout=5)
    except Exception as e:
        print(f"[TELEGRAM] Failed to send alert: {e}")


def send_trade_alert(decision: dict, result: dict | None):
    """Send a formatted trade alert."""
    action = decision.get("action", "?")
    symbol = decision.get("symbol", "?")
    confidence = decision.get("confidence", 0)
    reason = decision.get("reason", "N/A")
    strategy = decision.get("strategy", "?")

    emoji = "🟢" if action == "BUY" else "🔴" if action == "SELL" else "⚪"
    status = "✅ FILLED" if result else "❌ FAILED"

    msg = (
        f"{emoji} *{action} {symbol}*\n"
        f"Strategy: {strategy}\n"
        f"Confidence: {confidence:.0%}\n"
        f"Reason: {reason}\n"
        f"Status: {status}"
    )
    send_alert(msg)


def send_daily_summary(portfolio_value: float, daily_pnl: float, trades: int):
    """Send end-of-day summary."""
    emoji = "📈" if daily_pnl >= 0 else "📉"
    msg = (
        f"📊 *Daily Summary*\n"
        f"Portfolio: ₹{portfolio_value:,.0f}\n"
        f"Day P&L: {emoji} ₹{daily_pnl:+,.0f}\n"
        f"Trades: {trades}"
    )
    send_alert(msg)


def send_kill_switch_alert(daily_loss: float):
    """Send urgent alert when kill switch activates."""
    msg = (
        f"🚨 *KILL SWITCH ACTIVATED*\n"
        f"Daily loss: ₹{abs(daily_loss):,.0f}\n"
        f"All trading halted until tomorrow."
    )
    send_alert(msg)

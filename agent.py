#!/usr/bin/env python3
"""
TradeGuru — Autonomous AI Trading Agent
========================================
Main agent loop. Runs locally, analyzes markets with Claude,
executes trades on Groww (or paper trades for testing).

Usage:
    python agent.py --mode paper    # Test with fake money (DO THIS FIRST)
    python agent.py --mode live     # Real money on Groww
    python agent.py --once          # Run one cycle and exit (for testing)
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, date

import pytz
import schedule

import config
from analysis.indicators import compute_indicators, format_indicators_for_prompt
from analysis.screener import screen_stocks, filter_by_price_range
from analysis.claude_analyst import get_trading_decision, check_sell_signals
from risk.risk_manager import RiskManager
from alerts.telegram_bot import send_alert, send_trade_alert, send_kill_switch_alert, send_daily_summary


IST = pytz.timezone("Asia/Kolkata")

# Fancy console output
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    console = Console()
    HAS_RICH = True
except ImportError:
    HAS_RICH = False
    class FakeConsole:
        def print(self, *a, **kw): print(*a)
        def rule(self, *a, **kw): print("=" * 60)
    console = FakeConsole()


def get_broker(mode: str):
    """Initialize the right broker based on mode."""
    if mode == "live":
        from broker.groww_client import GrowwClient
        client = GrowwClient()
        if not client.authenticated:
            console.print("[bold red]Failed to connect to Groww. Exiting.[/bold red]" if HAS_RICH else "FAILED TO CONNECT TO GROWW")
            sys.exit(1)
        return client
    else:
        from broker.paper_trader import PaperTrader
        return PaperTrader()


def is_market_hours() -> bool:
    """Check if Indian stock market is currently open."""
    now = datetime.now(IST)

    # Weekend check
    if now.weekday() >= 5:  # Saturday=5, Sunday=6
        return False

    # Market hours: 9:15 AM - 3:30 PM IST
    market_open = now.replace(
        hour=config.MARKET_OPEN_HOUR, minute=config.MARKET_OPEN_MINUTE, second=0
    )
    market_close = now.replace(
        hour=config.MARKET_CLOSE_HOUR, minute=config.MARKET_CLOSE_MINUTE, second=0
    )

    return market_open <= now <= market_close


def is_safe_trading_time() -> bool:
    """Check if we're in the safe trading window (not first/last 15 min)."""
    now = datetime.now(IST)
    safe_start = now.replace(
        hour=config.MARKET_OPEN_HOUR, minute=config.SAFE_START_MINUTE, second=0
    )
    safe_end = now.replace(
        hour=config.SAFE_END_HOUR, minute=config.SAFE_END_MINUTE, second=0
    )
    return safe_start <= now <= safe_end


def get_portfolio_state(broker) -> dict:
    """Get current portfolio as a dict for Claude."""
    positions = broker.get_positions()
    state = {}
    if positions:
        for pos in positions:
            symbol = pos.get("tradingSymbol", pos.get("symbol", "?"))
            state[symbol] = {
                "qty": pos.get("quantity", 0),
                "avg_price": pos.get("averagePrice", 0),
                "ltp": pos.get("ltp", 0),
                "pnl": pos.get("pnl", 0),
            }
    return state


def run_cycle(broker, risk_manager: RiskManager, mode: str):
    """
    ONE CYCLE of the trading agent:
    1. Screen stocks
    2. Compute indicators
    3. Check existing positions for stop-loss/take-profit
    4. Ask Claude for decision
    5. Validate through risk manager
    6. Execute if approved
    """
    now = datetime.now(IST)
    console.rule(f"[bold]Cycle @ {now.strftime('%H:%M:%S')} IST — Mode: {mode.upper()}")

    # --- Step 0: Check risk status ---
    risk_status = risk_manager.get_status()
    if risk_status["kill_switch"]:
        console.print("[bold red]KILL SWITCH ACTIVE — skipping cycle[/bold red]" if HAS_RICH else "KILL SWITCH ACTIVE")
        return

    console.print(
        f"  Trades today: {risk_status['trades_today']} | "
        f"Daily P&L: ₹{risk_status['daily_pnl']:+.0f} | "
        f"Trades remaining: {risk_status['trades_remaining']}"
    )

    # --- Step 1: Get portfolio state ---
    portfolio_state = get_portfolio_state(broker)
    funds = broker.get_funds()
    available_cash = funds.get("availableCash", 0)

    if portfolio_state:
        console.print(f"\n  Current positions:")
        for sym, pos in portfolio_state.items():
            pnl = pos.get("pnl", 0)
            emoji = "📈" if pnl >= 0 else "📉"
            console.print(
                f"    {emoji} {sym}: {pos['qty']}x @ ₹{pos['avg_price']:.2f} "
                f"(now ₹{pos['ltp']:.2f}, P&L: ₹{pnl:+.2f})"
            )

    console.print(f"  Available cash: ₹{available_cash:.0f}\n")

    # --- Step 2: Check existing positions for stop-loss / take-profit ---
    for symbol, pos in portfolio_state.items():
        indicators_data = broker.get_historical_data(symbol, days=30)
        indicators = compute_indicators(indicators_data) if indicators_data else {}

        sell_signal = check_sell_signals(
            symbol=symbol,
            buy_price=pos["avg_price"],
            current_price=pos["ltp"],
            indicators=indicators,
        )

        if sell_signal:
            console.print(f"  ⚠️  Sell signal for {symbol}: {sell_signal['reason']}")

            # Validate through risk manager
            approved, reason = risk_manager.validate_trade(
                decision={**sell_signal, "quantity": pos["qty"]},
                available_cash=available_cash,
                current_positions=portfolio_state,
                stock_price=pos["ltp"],
            )

            if approved:
                result = broker.place_sell_order(symbol, pos["qty"])
                pnl = (pos["ltp"] - pos["avg_price"]) * pos["qty"]
                risk_manager.record_trade(pnl=pnl)
                send_trade_alert(sell_signal, result)
                # Update portfolio state after sell
                portfolio_state = get_portfolio_state(broker)
                funds = broker.get_funds()
                available_cash = funds.get("availableCash", 0)

    # --- Step 3: Screen stocks for new opportunities ---
    if not is_safe_trading_time() and mode != "paper":
        console.print("  ⏰ Outside safe trading window — skipping new trades")
        return

    console.print("  🔍 Screening stocks...")
    candidates = screen_stocks(broker, top_n=8)
    candidates = filter_by_price_range(candidates, max_price=config.MAX_POSITION_SIZE)

    if not candidates:
        console.print("  No interesting candidates found this cycle")
        return

    console.print(f"  Found {len(candidates)} candidates: "
                  f"{', '.join(c['symbol'] for c in candidates)}")

    # --- Step 4: Compute indicators for candidates ---
    all_indicators_text = []
    for candidate in candidates:
        symbol = candidate["symbol"]
        hist_data = broker.get_historical_data(symbol, days=30)

        if hist_data:
            indicators = compute_indicators(hist_data)
            text = format_indicators_for_prompt(symbol, indicators)
        else:
            # Use quote data as fallback
            text = (
                f"=== {symbol} ===\n"
                f"Price: ₹{candidate['ltp']}\n"
                f"Change: {candidate['change_pct']}%\n"
                f"(Historical data unavailable — limited analysis)\n"
            )

        all_indicators_text.append(text)

    indicators_combined = "\n\n".join(all_indicators_text)

    # --- Step 5: Ask Claude ---
    console.print("  🤖 Consulting Claude...")
    decision = get_trading_decision(
        indicators_text=indicators_combined,
        portfolio_state=portfolio_state,
        available_cash=available_cash,
        max_position_size=config.MAX_POSITION_SIZE,
    )

    if not decision:
        console.print("  Claude returned no decision — skipping")
        return

    action = decision.get("action", "HOLD")
    symbol = decision.get("symbol", "NONE")
    confidence = decision.get("confidence", 0)
    reason = decision.get("reason", "")

    # --- Step 6: HOLD = do nothing ---
    if action == "HOLD":
        console.print(f"  ⚪ HOLD — {reason}")
        return

    # --- Step 7: Validate through risk manager ---
    stock_quote = broker.get_quote(symbol) if symbol != "NONE" else None
    stock_price = stock_quote["ltp"] if stock_quote else 0

    # If Claude didn't specify quantity, calculate it
    if not decision.get("quantity") and action == "BUY" and stock_price > 0:
        max_qty = int(config.MAX_POSITION_SIZE / stock_price)
        decision["quantity"] = max(1, max_qty)

    approved, risk_reason = risk_manager.validate_trade(
        decision=decision,
        available_cash=available_cash,
        current_positions=portfolio_state,
        stock_price=stock_price,
    )

    if not approved:
        console.print(f"  🛑 BLOCKED by risk manager: {risk_reason}")
        return

    # --- Step 8: EXECUTE ---
    quantity = decision.get("quantity", 1)
    console.print(
        f"  ✅ EXECUTING: {action} {quantity}x {symbol} @ ₹{stock_price:.2f} "
        f"(confidence: {confidence:.0%})"
    )

    if action == "BUY":
        result = broker.place_buy_order(symbol, quantity)
    elif action == "SELL":
        result = broker.place_sell_order(symbol, quantity)
    else:
        result = None

    if result:
        risk_manager.record_trade()
        send_trade_alert(decision, result)
        console.print(f"  🎯 Order executed: {result}")
    else:
        console.print(f"  ❌ Order failed")
        send_trade_alert(decision, None)

    console.print("")


def main():
    parser = argparse.ArgumentParser(description="TradeGuru — AI Trading Agent")
    parser.add_argument(
        "--mode", choices=["paper", "live"],
        default=config.AGENT_MODE,
        help="Trading mode (default: from .env)"
    )
    parser.add_argument(
        "--once", action="store_true",
        help="Run one cycle and exit (for testing)"
    )
    args = parser.parse_args()

    mode = args.mode

    # Safety check for live mode
    if mode == "live":
        console.print("[bold red]⚠️  LIVE TRADING MODE[/bold red]" if HAS_RICH else "WARNING: LIVE TRADING MODE")
        console.print("This will use REAL MONEY on your Groww account.")
        confirm = input("Type 'YES I UNDERSTAND' to continue: ")
        if confirm != "YES I UNDERSTAND":
            print("Aborted.")
            sys.exit(0)

    # Initialize
    broker = get_broker(mode)
    risk_manager = RiskManager()

    if HAS_RICH:
        console.print(Panel(
            f"[bold]TradeGuru Agent Started[/bold]\n"
            f"Mode: {mode.upper()}\n"
            f"Cycle: Every {config.CYCLE_INTERVAL_MINUTES} minutes\n"
            f"Max position: ₹{config.MAX_POSITION_SIZE}\n"
            f"Max daily loss: ₹{config.MAX_DAILY_LOSS}\n"
            f"Stocks: Nifty 50 ({len(config.ALLOWED_STOCKS)} stocks)",
            title="🤖 TradeGuru",
            border_style="blue",
        ))
    else:
        print(f"\n{'='*50}")
        print(f"TradeGuru Agent — Mode: {mode.upper()}")
        print(f"Cycle: {config.CYCLE_INTERVAL_MINUTES}min | Max pos: ₹{config.MAX_POSITION_SIZE}")
        print(f"{'='*50}\n")

    send_alert(f"🤖 TradeGuru started in {mode.upper()} mode")

    # Single cycle mode
    if args.once:
        run_cycle(broker, risk_manager, mode)
        return

    # Main loop
    print(f"Agent running. Cycles every {config.CYCLE_INTERVAL_MINUTES} minutes.")
    print("Press Ctrl+C to stop.\n")

    while True:
        try:
            if is_market_hours() or mode == "paper":
                run_cycle(broker, risk_manager, mode)
            else:
                now = datetime.now(IST)
                console.print(
                    f"[dim]Market closed ({now.strftime('%H:%M')} IST). "
                    f"Waiting...[/dim]" if HAS_RICH
                    else f"Market closed ({now.strftime('%H:%M')} IST). Waiting..."
                )

            # Sleep until next cycle
            time.sleep(config.CYCLE_INTERVAL_MINUTES * 60)

        except KeyboardInterrupt:
            console.print("\n[bold]Agent stopped by user.[/bold]" if HAS_RICH else "\nAgent stopped.")

            # Send daily summary
            if hasattr(broker, "get_portfolio_value"):
                portfolio_val = broker.get_portfolio_value()
            else:
                portfolio_val = 0

            risk_status = risk_manager.get_status()
            send_daily_summary(
                portfolio_value=portfolio_val,
                daily_pnl=risk_status["daily_pnl"],
                trades=risk_status["trades_today"],
            )
            break

        except Exception as e:
            console.print(f"[bold red]ERROR in cycle: {e}[/bold red]" if HAS_RICH else f"ERROR: {e}")
            send_alert(f"⚠️ TradeGuru error: {e}")
            time.sleep(60)  # Wait a minute before retrying


if __name__ == "__main__":
    main()

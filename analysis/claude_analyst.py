"""
Claude Analyst — The AI Brain
Sends market data to Claude and gets back structured trading decisions.
"""
import json
import anthropic
import config


# The system prompt that turns Claude into a trading analyst
SYSTEM_PROMPT = """You are an autonomous stock trading agent for the Indian stock market (NSE).
You analyze technical indicators and market data, then output a structured trading decision.

RULES YOU MUST FOLLOW:
1. You can only output BUY, SELL, or HOLD decisions
2. You must output valid JSON and nothing else
3. Be conservative — only recommend BUY when multiple indicators align bullishly
4. Always include a confidence score (0.0 to 1.0)
5. Never recommend buying when RSI > 75 (overbought)
6. Never recommend holding when stop-loss is hit
7. Prefer high-volume confirmation for any trade
8. Think in terms of risk/reward — is the potential gain worth the potential loss?

STRATEGY FRAMEWORK:
- MOMENTUM: Buy when RSI crosses above 30 (oversold recovery) + MACD bullish crossover + EMA9 > EMA21
- MEAN REVERSION: Buy when price touches lower Bollinger Band + RSI < 35 + volume spike
- BREAKOUT: Buy when price breaks above BB upper band + volume > 1.5x average + strong uptrend
- SELL triggers: RSI > 75, price hits upper BB + weakening momentum, MACD bearish crossover

OUTPUT FORMAT (strict JSON, no other text):
{
  "action": "BUY" | "SELL" | "HOLD",
  "symbol": "STOCKNAME",
  "confidence": 0.0-1.0,
  "quantity": number_of_shares,
  "reason": "Brief explanation of why",
  "strategy": "MOMENTUM" | "MEAN_REVERSION" | "BREAKOUT" | "STOP_LOSS" | "TAKE_PROFIT",
  "risk_level": "LOW" | "MEDIUM" | "HIGH"
}

If analyzing multiple stocks and none are good trades, output:
{
  "action": "HOLD",
  "symbol": "NONE",
  "confidence": 1.0,
  "reason": "No clear setups found across screened stocks",
  "strategy": "NONE",
  "risk_level": "LOW"
}"""


def get_trading_decision(
    indicators_text: str,
    portfolio_state: dict,
    available_cash: float,
    max_position_size: float,
) -> dict | None:
    """
    Send market data to Claude and get a trading decision.

    Args:
        indicators_text: Formatted technical indicators for screened stocks
        portfolio_state: Current holdings and their P&L
        available_cash: How much cash is available to trade
        max_position_size: Maximum allowed per-trade amount

    Returns:
        Parsed decision dict or None if error
    """
    client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    # Build the user prompt with all context
    portfolio_str = json.dumps(portfolio_state, indent=2) if portfolio_state else "No open positions"

    user_prompt = f"""CURRENT PORTFOLIO STATE:
Available cash: ₹{available_cash:.0f}
Max position size: ₹{max_position_size:.0f}
Current holdings:
{portfolio_str}

SCREENED STOCKS WITH TECHNICAL INDICATORS:
{indicators_text}

Based on the above data, what is your trading decision? Remember:
- Only trade if you have high confidence (>= 0.7)
- Position size should be appropriate for ₹{available_cash:.0f} available cash
- Calculate quantity based on stock price and max position size of ₹{max_position_size:.0f}
- Check if any existing positions need to be sold (stop-loss or take-profit hit)
- Output ONLY valid JSON, no other text."""

    try:
        response = client.messages.create(
            model=config.CLAUDE_MODEL,
            max_tokens=config.CLAUDE_MAX_TOKENS,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_prompt}],
        )

        # Extract text from response
        raw_text = response.content[0].text.strip()

        # Clean up: remove markdown code fences if present
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[1]  # Remove first line
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            raw_text = raw_text.strip()

        # Parse JSON
        decision = json.loads(raw_text)

        # Validate required fields
        required = ["action", "confidence"]
        for field in required:
            if field not in decision:
                print(f"[CLAUDE] ✗ Missing field in response: {field}")
                return None

        # Validate action
        if decision["action"] not in ("BUY", "SELL", "HOLD"):
            print(f"[CLAUDE] ✗ Invalid action: {decision['action']}")
            return None

        print(f"[CLAUDE] ✓ Decision: {decision['action']} "
              f"{decision.get('symbol', '')} "
              f"(confidence: {decision['confidence']:.0%}, "
              f"reason: {decision.get('reason', 'N/A')})")

        return decision

    except json.JSONDecodeError as e:
        print(f"[CLAUDE] ✗ Failed to parse JSON response: {e}")
        print(f"[CLAUDE] Raw response: {raw_text[:200]}")
        return None
    except anthropic.APIError as e:
        print(f"[CLAUDE] ✗ API error: {e}")
        return None
    except Exception as e:
        print(f"[CLAUDE] ✗ Unexpected error: {e}")
        return None


def check_sell_signals(
    symbol: str,
    buy_price: float,
    current_price: float,
    indicators: dict,
) -> dict | None:
    """
    Quick check if an existing position should be sold.
    This runs BEFORE the main analysis to handle stop-loss/take-profit.
    """
    pnl_pct = ((current_price - buy_price) / buy_price) * 100

    # Hard stop-loss
    if pnl_pct <= -config.STOP_LOSS_PCT:
        return {
            "action": "SELL",
            "symbol": symbol,
            "confidence": 1.0,
            "reason": f"Stop-loss triggered: {pnl_pct:.1f}% loss",
            "strategy": "STOP_LOSS",
            "risk_level": "HIGH",
        }

    # Take profit
    if pnl_pct >= config.TAKE_PROFIT_PCT:
        return {
            "action": "SELL",
            "symbol": symbol,
            "confidence": 0.9,
            "reason": f"Take-profit triggered: {pnl_pct:.1f}% gain",
            "strategy": "TAKE_PROFIT",
            "risk_level": "LOW",
        }

    # RSI overbought while in profit — consider selling
    rsi = indicators.get("rsi_14")
    if rsi and rsi > 75 and pnl_pct > 1:
        return {
            "action": "SELL",
            "symbol": symbol,
            "confidence": 0.75,
            "reason": f"RSI overbought ({rsi}) with {pnl_pct:.1f}% profit — locking gains",
            "strategy": "MOMENTUM",
            "risk_level": "MEDIUM",
        }

    return None

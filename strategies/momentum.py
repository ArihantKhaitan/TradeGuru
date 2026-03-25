"""
Momentum Strategy
Generates buy/sell signals based on RSI + MACD + EMA alignment.
Used as additional input for Claude's decision-making.
"""


def evaluate(indicators: dict) -> dict:
    """
    Evaluate momentum signals for a stock.

    Returns:
        {
            "signal": "BUY" | "SELL" | "NEUTRAL",
            "strength": 0.0-1.0,
            "reasons": [list of reasons]
        }
    """
    if "error" in indicators:
        return {"signal": "NEUTRAL", "strength": 0, "reasons": ["No data"]}

    score = 0  # -3 to +3 scale
    reasons = []

    # RSI signal
    rsi = indicators.get("rsi_14")
    if rsi is not None:
        if rsi < 30:
            score += 1
            reasons.append(f"RSI oversold ({rsi:.0f})")
        elif rsi < 40:
            score += 0.5
            reasons.append(f"RSI approaching oversold ({rsi:.0f})")
        elif rsi > 70:
            score -= 1
            reasons.append(f"RSI overbought ({rsi:.0f})")
        elif rsi > 60:
            score -= 0.5
            reasons.append(f"RSI approaching overbought ({rsi:.0f})")

    # MACD crossover
    macd_cross = indicators.get("macd_crossover")
    macd_hist = indicators.get("macd_histogram")
    if macd_cross == "BULLISH":
        score += 1
        reasons.append("MACD bullish crossover")
        if macd_hist and macd_hist > 0:
            score += 0.5
            reasons.append("MACD histogram positive & growing")
    elif macd_cross == "BEARISH":
        score -= 1
        reasons.append("MACD bearish crossover")

    # EMA trend
    ema_trend = indicators.get("ema_trend")
    if ema_trend == "BULLISH":
        score += 1
        reasons.append("EMA 9 > EMA 21 (uptrend)")
    elif ema_trend == "BEARISH":
        score -= 1
        reasons.append("EMA 9 < EMA 21 (downtrend)")

    # Volume confirmation
    vol_signal = indicators.get("volume_signal")
    if vol_signal == "HIGH":
        # High volume amplifies the signal
        if score > 0:
            score += 0.5
            reasons.append("High volume confirms bullish move")
        elif score < 0:
            score -= 0.5
            reasons.append("High volume confirms bearish move")

    # Convert score to signal
    if score >= 2:
        signal = "BUY"
        strength = min(score / 3, 1.0)
    elif score <= -2:
        signal = "SELL"
        strength = min(abs(score) / 3, 1.0)
    else:
        signal = "NEUTRAL"
        strength = 0.3

    return {
        "signal": signal,
        "strength": round(strength, 2),
        "score": round(score, 1),
        "reasons": reasons,
    }

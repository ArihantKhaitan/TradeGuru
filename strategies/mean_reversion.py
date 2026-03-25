"""
Mean Reversion Strategy
Buys when price is at lower Bollinger Band with oversold RSI.
Sells when price returns to mean or hits upper band.
"""


def evaluate(indicators: dict) -> dict:
    """
    Evaluate mean reversion signals.

    Returns:
        {
            "signal": "BUY" | "SELL" | "NEUTRAL",
            "strength": 0.0-1.0,
            "reasons": [list of reasons]
        }
    """
    if "error" in indicators:
        return {"signal": "NEUTRAL", "strength": 0, "reasons": ["No data"]}

    score = 0
    reasons = []

    bb_signal = indicators.get("bb_signal")
    bb_position = indicators.get("bb_position")
    rsi = indicators.get("rsi_14")

    # Core mean reversion: price near lower band + oversold
    if bb_signal == "NEAR_LOWER":
        score += 1
        reasons.append(f"Price near lower Bollinger Band (pos: {bb_position})")
        if rsi and rsi < 35:
            score += 1.5
            reasons.append(f"RSI confirms oversold ({rsi:.0f})")
        elif rsi and rsi < 45:
            score += 0.5
            reasons.append(f"RSI leaning oversold ({rsi:.0f})")

    # Price near upper band = potential sell (reversion from top)
    elif bb_signal == "NEAR_UPPER":
        score -= 1
        reasons.append(f"Price near upper Bollinger Band (pos: {bb_position})")
        if rsi and rsi > 65:
            score -= 1
            reasons.append(f"RSI confirms overbought ({rsi:.0f})")

    # Volume spike at extremes strengthens signal
    vol_signal = indicators.get("volume_signal")
    if vol_signal == "HIGH" and abs(score) > 0:
        score *= 1.3
        reasons.append("Volume spike confirms reversal potential")

    # Price change context — big drop + oversold = stronger buy signal
    price_change = indicators.get("price_change_1d")
    if price_change and price_change < -2 and score > 0:
        score += 0.5
        reasons.append(f"Sharp 1-day drop ({price_change:.1f}%) — bounce candidate")

    # Convert
    if score >= 2:
        signal = "BUY"
        strength = min(score / 3, 1.0)
    elif score <= -1.5:
        signal = "SELL"
        strength = min(abs(score) / 3, 1.0)
    else:
        signal = "NEUTRAL"
        strength = 0.2

    return {
        "signal": signal,
        "strength": round(strength, 2),
        "score": round(score, 1),
        "reasons": reasons,
    }

"""
Technical Indicators
Computes RSI, MACD, Bollinger Bands, VWAP, EMA locally.
Uses the `ta` library (pure Python, no ta-lib C dependency needed).
"""
import pandas as pd
import ta


def compute_indicators(ohlcv_data: list[dict]) -> dict:
    """
    Takes raw OHLCV data (list of dicts with open, high, low, close, volume)
    and returns a dict of all computed indicators.

    Returns a summary dict that gets sent to Claude for analysis.
    """
    if not ohlcv_data or len(ohlcv_data) < 20:
        return {"error": "Insufficient data (need at least 20 candles)"}

    df = pd.DataFrame(ohlcv_data)

    # Ensure columns exist
    for col in ["open", "high", "low", "close", "volume"]:
        if col not in df.columns:
            return {"error": f"Missing column: {col}"}

    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["high"] = pd.to_numeric(df["high"], errors="coerce")
    df["low"] = pd.to_numeric(df["low"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce")

    result = {}

    # --- RSI (14-period) ---
    rsi = ta.momentum.RSIIndicator(df["close"], window=14)
    result["rsi_14"] = round(rsi.rsi().iloc[-1], 2) if not rsi.rsi().isna().iloc[-1] else None
    result["rsi_signal"] = (
        "OVERSOLD" if result["rsi_14"] and result["rsi_14"] < 30
        else "OVERBOUGHT" if result["rsi_14"] and result["rsi_14"] > 70
        else "NEUTRAL"
    )

    # --- MACD ---
    macd = ta.trend.MACD(df["close"])
    result["macd_line"] = round(macd.macd().iloc[-1], 4) if not macd.macd().isna().iloc[-1] else None
    result["macd_signal"] = round(macd.macd_signal().iloc[-1], 4) if not macd.macd_signal().isna().iloc[-1] else None
    result["macd_histogram"] = round(macd.macd_diff().iloc[-1], 4) if not macd.macd_diff().isna().iloc[-1] else None
    if result["macd_line"] is not None and result["macd_signal"] is not None:
        result["macd_crossover"] = (
            "BULLISH" if result["macd_line"] > result["macd_signal"]
            else "BEARISH"
        )
    else:
        result["macd_crossover"] = "UNKNOWN"

    # --- Bollinger Bands (20, 2) ---
    bb = ta.volatility.BollingerBands(df["close"], window=20, window_dev=2)
    result["bb_upper"] = round(bb.bollinger_hband().iloc[-1], 2) if not bb.bollinger_hband().isna().iloc[-1] else None
    result["bb_middle"] = round(bb.bollinger_mavg().iloc[-1], 2) if not bb.bollinger_mavg().isna().iloc[-1] else None
    result["bb_lower"] = round(bb.bollinger_lband().iloc[-1], 2) if not bb.bollinger_lband().isna().iloc[-1] else None
    current_price = df["close"].iloc[-1]
    if result["bb_upper"] and result["bb_lower"]:
        bb_position = (current_price - result["bb_lower"]) / (result["bb_upper"] - result["bb_lower"])
        result["bb_position"] = round(bb_position, 2)  # 0 = at lower band, 1 = at upper band
        result["bb_signal"] = (
            "NEAR_LOWER" if bb_position < 0.2
            else "NEAR_UPPER" if bb_position > 0.8
            else "MIDDLE"
        )
    else:
        result["bb_position"] = None
        result["bb_signal"] = "UNKNOWN"

    # --- EMA 9 & 21 ---
    ema9 = ta.trend.EMAIndicator(df["close"], window=9)
    ema21 = ta.trend.EMAIndicator(df["close"], window=21)
    result["ema_9"] = round(ema9.ema_indicator().iloc[-1], 2) if not ema9.ema_indicator().isna().iloc[-1] else None
    result["ema_21"] = round(ema21.ema_indicator().iloc[-1], 2) if not ema21.ema_indicator().isna().iloc[-1] else None
    if result["ema_9"] and result["ema_21"]:
        result["ema_trend"] = "BULLISH" if result["ema_9"] > result["ema_21"] else "BEARISH"
    else:
        result["ema_trend"] = "UNKNOWN"

    # --- Volume analysis ---
    avg_volume_20 = df["volume"].tail(20).mean()
    current_volume = df["volume"].iloc[-1]
    result["volume_ratio"] = round(current_volume / avg_volume_20, 2) if avg_volume_20 > 0 else None
    result["volume_signal"] = (
        "HIGH" if result["volume_ratio"] and result["volume_ratio"] > 1.5
        else "LOW" if result["volume_ratio"] and result["volume_ratio"] < 0.5
        else "NORMAL"
    )

    # --- Price summary ---
    result["current_price"] = round(current_price, 2)
    result["price_change_1d"] = round(
        ((current_price - df["close"].iloc[-2]) / df["close"].iloc[-2]) * 100, 2
    ) if len(df) >= 2 else None
    result["price_change_5d"] = round(
        ((current_price - df["close"].iloc[-6]) / df["close"].iloc[-6]) * 100, 2
    ) if len(df) >= 6 else None

    # --- ATR (Average True Range) for volatility ---
    atr = ta.volatility.AverageTrueRange(df["high"], df["low"], df["close"], window=14)
    result["atr_14"] = round(atr.average_true_range().iloc[-1], 2) if not atr.average_true_range().isna().iloc[-1] else None

    return result


def format_indicators_for_prompt(symbol: str, indicators: dict) -> str:
    """Format indicators into a clean string for the Claude prompt."""
    if "error" in indicators:
        return f"{symbol}: {indicators['error']}"

    lines = [
        f"=== {symbol} ===",
        f"Price: ₹{indicators.get('current_price', '?')}",
        f"1-day change: {indicators.get('price_change_1d', '?')}%",
        f"5-day change: {indicators.get('price_change_5d', '?')}%",
        f"RSI(14): {indicators.get('rsi_14', '?')} → {indicators.get('rsi_signal', '?')}",
        f"MACD: {indicators.get('macd_crossover', '?')} (hist: {indicators.get('macd_histogram', '?')})",
        f"Bollinger: {indicators.get('bb_signal', '?')} (position: {indicators.get('bb_position', '?')})",
        f"EMA 9/21: {indicators.get('ema_trend', '?')}",
        f"Volume ratio: {indicators.get('volume_ratio', '?')}x avg → {indicators.get('volume_signal', '?')}",
        f"ATR(14): ₹{indicators.get('atr_14', '?')}",
    ]
    return "\n".join(lines)

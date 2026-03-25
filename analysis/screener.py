"""
Stock Screener
Pre-filters the Nifty 50 list to find stocks worth analyzing.
Saves Claude API calls by only sending interesting stocks for deep analysis.
"""
import config


def screen_stocks(broker_client, top_n: int = 10) -> list[dict]:
    """
    Quick screen of allowed stocks. Returns top N most interesting ones
    based on price movement and volume — these get sent to Claude.

    This is a cheap pre-filter (just quotes, no historical data needed).
    """
    candidates = []

    for symbol in config.ALLOWED_STOCKS:
        quote = broker_client.get_quote(symbol)
        if not quote or quote["ltp"] == 0:
            continue

        # Score based on movement and volume
        abs_change = abs(quote.get("change_pct", 0))
        score = abs_change  # Simple: most volatile stocks are most interesting

        candidates.append({
            "symbol": symbol,
            "ltp": quote["ltp"],
            "change_pct": quote.get("change_pct", 0),
            "volume": quote.get("volume", 0),
            "score": score,
        })

    # Sort by score descending, return top N
    candidates.sort(key=lambda x: x["score"], reverse=True)
    return candidates[:top_n]


def filter_by_price_range(stocks: list[dict], max_price: float = 5000) -> list[dict]:
    """
    Filter stocks by price — with ₹5-10K capital, you can't buy
    expensive stocks like MRF (₹1.2L). Focus on stocks where you
    can buy at least 1-2 shares.
    """
    return [s for s in stocks if s["ltp"] <= max_price]

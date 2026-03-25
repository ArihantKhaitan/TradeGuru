"""
TradeGuru Configuration
All risk parameters, stock lists, and agent settings.
"""
import os
from dotenv import load_dotenv

load_dotenv()

# =============================================================================
# API KEYS
# =============================================================================
GROWW_API_KEY = os.getenv("GROWW_API_KEY")
GROWW_API_SECRET = os.getenv("GROWW_API_SECRET")
GROWW_TOTP_SECRET = os.getenv("GROWW_TOTP_SECRET")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# =============================================================================
# AGENT MODE
# =============================================================================
AGENT_MODE = os.getenv("AGENT_MODE", "paper")  # "paper" or "live"

# =============================================================================
# RISK PARAMETERS — THESE ARE YOUR GUARDRAILS
# Claude CANNOT override these. They are hard-coded limits.
# =============================================================================
STARTING_CAPITAL = 10000          # ₹10K starting
MAX_POSITION_SIZE = 1500          # Max ₹ in a single stock position
MAX_PORTFOLIO_EXPOSURE = 8000     # Max total ₹ invested at any time
MAX_DAILY_LOSS = 500              # Kill switch: stop trading if daily loss exceeds this
MAX_TRADES_PER_DAY = 10           # Prevent overtrading
MAX_OPEN_POSITIONS = 5            # Max number of stocks held simultaneously
STOP_LOSS_PCT = 3.0               # Auto stop-loss: sell if stock drops 3% from buy price
TAKE_PROFIT_PCT = 5.0             # Auto take-profit: sell if stock rises 5% from buy price
MIN_CONFIDENCE = 0.7              # Claude must have >= 70% confidence to trigger a trade

# =============================================================================
# TIMING
# =============================================================================
CYCLE_INTERVAL_MINUTES = 15       # How often the agent analyzes & trades
MARKET_OPEN_HOUR = 9
MARKET_OPEN_MINUTE = 15
MARKET_CLOSE_HOUR = 15
MARKET_CLOSE_MINUTE = 30
# Don't trade in first 15 min (volatile) or last 15 min
SAFE_START_MINUTE = 30            # Start trading at 9:30 AM
SAFE_END_HOUR = 15
SAFE_END_MINUTE = 15              # Stop new trades at 3:15 PM

# =============================================================================
# STOCK UNIVERSE — Only trade these stocks
# Nifty 50 large-caps: liquid, lower spread, less manipulation risk
# =============================================================================
ALLOWED_STOCKS = [
    # Banks & Financial
    "HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK",
    "INDUSINDBK", "BAJFINANCE", "BAJAJFINSV",
    # IT
    "TCS", "INFY", "WIPRO", "HCLTECH", "TECHM", "LTIMindtree",
    # Energy & Materials
    "RELIANCE", "ONGC", "NTPC", "POWERGRID", "COALINDIA",
    "ADANIENT", "ADANIPORTS",
    # Auto
    "TATAMOTORS", "MARUTI", "M&M", "BAJAJ-AUTO", "HEROMOTOCO",
    # FMCG & Consumer
    "HINDUNILVR", "ITC", "NESTLEIND", "TITAN", "ASIANPAINT",
    # Pharma & Health
    "SUNPHARMA", "DRREDDY", "CIPLA", "APOLLOHOSP",
    # Industrial
    "LTIM", "ULTRACEMCO", "GRASIM", "JSWSTEEL", "TATASTEEL",
    "HINDALCO",
    # Telecom & Others
    "BHARTIARTL", "BRITANNIA", "EICHERMOT", "DIVISLAB",
    "SBILIFE", "HDFCLIFE", "TRENT",
]

# =============================================================================
# CLAUDE MODEL CONFIG
# =============================================================================
CLAUDE_MODEL = "claude-sonnet-4-20250514"  # Sonnet for speed + cost efficiency
CLAUDE_MAX_TOKENS = 1024

# =============================================================================
# FILE PATHS
# =============================================================================
TRADE_LOG_PATH = "data/trades.json"
PORTFOLIO_PATH = "data/portfolio.json"
AGENT_LOG_PATH = "data/agent.log"

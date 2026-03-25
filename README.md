# TradeGuru — Autonomous AI Trading Agent for Indian Markets

An autonomous stock trading agent that uses Claude (Anthropic API) to analyze market data and execute trades on Groww. Runs locally on your machine during market hours.

## What it does

Every N minutes during market hours (9:15 AM - 3:30 PM IST):
1. Pulls real-time market data from Groww API
2. Computes technical indicators (RSI, MACD, VWAP, Bollinger Bands)
3. Sends structured analysis to Claude via Anthropic API
4. Claude returns a JSON decision: BUY / SELL / HOLD
5. Risk gate validates the decision (position sizing, max loss, etc.)
6. If approved, executes the order on Groww
7. Logs everything, sends Telegram alert, sleeps until next cycle

## Architecture

```
tradeguru/
├── agent.py                 # Main agent loop (THIS IS THE BRAIN)
├── config.py                # All configuration & risk parameters
├── broker/
│   ├── groww_client.py      # Groww API wrapper
│   └── paper_trader.py      # Paper trading simulator
├── analysis/
│   ├── indicators.py        # Technical indicator calculations
│   ├── screener.py          # Stock screening & filtering
│   └── claude_analyst.py    # Claude API integration
├── risk/
│   ├── risk_manager.py      # Position sizing, max loss, kill switch
│   └── portfolio.py         # Portfolio state tracking
├── alerts/
│   └── telegram_bot.py      # Telegram notifications
├── data/
│   ├── trades.json          # Trade log
│   └── portfolio.json       # Current portfolio state
├── strategies/
│   ├── momentum.py          # RSI + MACD momentum strategy
│   ├── mean_reversion.py    # Bollinger Band mean reversion
│   └── breakout.py          # Volume breakout strategy
├── backtest/
│   └── backtester.py        # Simple backtesting engine
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

### 1. Prerequisites
- Python 3.10+
- Groww account with API access (₹499/mo)
- Anthropic API key
- (Optional) Telegram bot for alerts

### 2. Install
```bash
cd tradeguru
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env
# Edit .env with your API keys
```

### 3. Get Groww API Keys
1. Go to https://groww.in/trade-api
2. Subscribe to API (₹499/mo)
3. Generate API Key & Secret from Groww Cloud page
4. Generate TOTP token for authentication
5. Add to .env file

### 4. Run in Paper Mode First (IMPORTANT!)
```bash
python agent.py --mode paper
```
This simulates trades without using real money. Run for at least a week before going live.

### 5. Go Live
```bash
python agent.py --mode live
```

## Risk Parameters (config.py)

| Parameter | Default | Description |
|-----------|---------|-------------|
| MAX_POSITION_SIZE | 1000 | Max ₹ per single trade |
| MAX_PORTFOLIO_EXPOSURE | 8000 | Max total invested at once |
| MAX_DAILY_LOSS | 500 | Kill switch triggers at this loss |
| MAX_TRADES_PER_DAY | 10 | Prevents overtrading |
| STOP_LOSS_PCT | 3.0 | Auto stop-loss per position |
| TAKE_PROFIT_PCT | 5.0 | Auto take-profit per position |
| CYCLE_INTERVAL_MINUTES | 15 | How often the agent runs |
| ALLOWED_STOCKS | Nifty 50 | Only trades these stocks |

## SEBI Compliance Notes
- This is for personal use only (you + family)
- Keep under 10 orders/second (agent does ~1 order per 15 min)
- Register a static IP with Groww if required
- Do NOT sell/distribute this as a trading strategy without SEBI RA registration

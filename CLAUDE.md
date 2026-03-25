# TradeGuru — AI Trading Agent

## What is this?
An autonomous stock trading agent for Indian markets (NSE). Uses Claude (Anthropic API) to analyze technical indicators and execute trades on Groww.

## Architecture
- `agent.py` — Main loop. Runs every 15 min during market hours.
- `broker/groww_client.py` — Groww API wrapper (real money)
- `broker/paper_trader.py` — Paper trading simulator (same interface)
- `analysis/indicators.py` — RSI, MACD, Bollinger Bands, EMA, ATR using `ta` library
- `analysis/screener.py` — Pre-filters Nifty 50 to find interesting stocks
- `analysis/claude_analyst.py` — Sends data to Claude API, gets JSON trading decisions
- `risk/risk_manager.py` — Hard-coded safety rules Claude CANNOT override
- `alerts/telegram_bot.py` — Trade notifications via Telegram
- `config.py` — All settings, risk params, API keys (from .env)

## Key Design Decisions
- Paper trader mirrors GrowwClient interface exactly — agent.py doesn't know the difference
- Risk manager is a HARD gate — Claude's decisions pass through it, and it can block any trade
- Kill switch activates on daily loss > ₹500, halts all trading until next day
- Only Nifty 50 stocks, max ₹1500 per position, max 5 open positions
- Claude outputs strict JSON: {action, symbol, confidence, quantity, reason, strategy, risk_level}
- Stop-loss (3%) and take-profit (5%) are checked BEFORE Claude analysis each cycle

## Tech Stack
- Python 3.10+, FastAPI (if adding web dashboard later)
- `growwapi` for Groww, `anthropic` for Claude, `ta` for indicators
- `rich` for pretty console output, `schedule` for timing
- Data stored in JSON files (trades.json, portfolio.json)

## Commands
```bash
python agent.py --mode paper          # Paper trading (test mode)
python agent.py --mode paper --once   # Single cycle test
python agent.py --mode live           # Real money (requires confirmation)
```

## When editing
- NEVER weaken risk_manager.py checks — these protect real money
- NEVER remove the kill switch
- If changing Claude's system prompt in claude_analyst.py, keep the JSON output format strict
- Test everything in paper mode first
- The .env file has API keys — never commit it

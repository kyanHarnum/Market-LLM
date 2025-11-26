# Market LLM Starter (EOD equities)

This is a minimal, explainable prototype you can extend into a market‑tracking assistant that proposes trades.

## What it does
- Pulls daily OHLCV for a symbol universe (default: SPY, QQQ, AAPL, MSFT, NVDA) using `yfinance`
- Computes indicators: SMA(20), SMA(100), RSI(14), ATR(14)
- Simple long-only rule: go long when `SMA20 > SMA100`, RSI in [45, 65], and ATR% > threshold
- Vectorized backtest with realistic frictions (slippage + fees) and volatility-based sizing
- Produces a summary report (CAGR, Sharpe, Max Drawdown, win rate) and a PNG equity curve
- Generates an LLM-style human-readable "trade ticket" for the latest signal (no API key needed)

## Install
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run a backtest (5–10 minutes of data download on first run)
```bash
python -m src.main_backtest
```
Outputs:
- `artifacts/backtest_report.json`
- `artifacts/equity_curve.png`
- `artifacts/trade_tickets.csv`

## Next steps
- Swap the rule for your own signal(s) or train a model (sklearn, xgboost) on the same features
- Add universe selection, sector filters, earnings/news features
- Wire up paper/live trading via Alpaca/IBKR (see `src/main_paper.py` stub)
- Put a small LLM in front to format/justify proposed trades to a human

**Disclaimer:** Educational use only. Not investment advice.



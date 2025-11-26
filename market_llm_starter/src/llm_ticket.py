from typing import Dict

def render_trade_ticket(signal_row: Dict) -> str:
    # A lightweight "LLM-like" explainer that formats a decision as a readable ticket.
    # Replace this with a real LLM call later if you want natural language reasoning.
    return (
        f"""TRADE TICKET
Symbol: {signal_row['symbol']}
Action: {signal_row['action']}
Entry:  {signal_row['entry_price']:.2f}
Size:   {signal_row['shares']} shares

Thesis: SMA20 > SMA100 indicates an uptrend. RSI in [45,65] suggests momentum without overbought extremes.
ATR% above threshold implies sufficient movement for risk-adjusted opportunity.

Risk:
- Volatility-based stop at ~1 ATR from entry.
- Per-trade risk capped at {signal_row['risk_perc']*100:.1f}% of equity.
- Daily slippage/fees modeled in backtest.

Notes: This is rules-based and auditable. Consider position overlap and earnings dates before execution.
"""
    )

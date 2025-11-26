import pandas as pd, numpy as np
from typing import Dict
from .features import add_indicators
from .strategy import signal_rules

def vectorized_backtest(data: Dict[str,pd.DataFrame], cfg) -> dict:
    # Compute features & signals per symbol
    feats = {s: add_indicators(df) for s, df in data.items()}
    sigs  = {s: signal_rules(f, cfg.atr_threshold_pct) for s, f in feats.items()}

    # Align on dates
    dates = sorted(set().union(*[f.index for f in feats.values()]))
    dates = pd.DatetimeIndex(dates)
    equity = pd.Series(index=dates, dtype=float)
    equity.iloc[0] = cfg.initial_equity

    pos = {s: 0 for s in data}
    cash = cfg.initial_equity
    holdings = 0.0
    tickets = []

    # Helper: commission & slippage
    def apply_costs(price, shares):
        slip = price * (cfg.slippage_bps/10000.0)
        fee  = abs(shares) * cfg.fee_per_share
        return price + np.sign(shares)*slip, fee

    # Iterate day by day (rebalance at close, fill at next open)
    prev_prices = {s: None for s in data}
    for i, dt in enumerate(dates):
        # Mark-to-market current holdings at Close
        daily_holdings = 0.0
        for s, f in feats.items():
            if dt in f.index:
                px = f.loc[dt, "Close"]
                daily_holdings += pos[s] * px
        equity.iloc[i] = cash + daily_holdings

        # Generate target positions using today's signals, size by ATR risk
        # Execute on next day open (if available)
        if i+1 < len(dates):
            next_dt = dates[i+1]
            # Determine current open prices on next day for all symbols
            opens = {}
            for s, f in feats.items():
                if next_dt in f.index:
                    opens[s] = f.loc[next_dt, "Open"]
            # Rank by signal strength (here binary; tie-breaker by ATR% descending)
            ranked = []
            for s, f in feats.items():
                if dt in f.index:
                    sig = sigs[s].loc[dt]
                    atr = f.loc[dt, "ATR14"]
                    close = f.loc[dt, "Close"]
                    atr_val = atr if pd.notna(atr) else 0.0
                    ranked.append((s, sig, atr_val, close))
            ranked.sort(key=lambda x: (x[1], x[2]), reverse=True)

            # Limit number of concurrent positions
            targets = {s:0 for s in data}
            longs_selected = [s for s, sig, _, _ in ranked if sig==1][:cfg.max_positions]
            # Volatility (ATR) position sizing: risk 1% of equity per name
            per_name_risk = equity.iloc[i] * cfg.risk_per_trade
            for s in longs_selected:
                f = feats[s]
                if dt in f.index and next_dt in f.index:
                    atr = f.loc[dt, "ATR14"]
                    px = opens.get(s)
                    if atr and px and atr>0:
                        shares = int(max(0, (per_name_risk / atr)))
                        targets[s] = shares

            # Rebalance: sell extras and buy shortages
            for s in data:
                target = targets[s]
                if next_dt not in feats[s].index or s not in opens:
                    continue
                px_open = opens[s]
                diff = target - pos[s]
                if diff != 0:
                    # Apply slippage & fee
                    px_eff, fee = apply_costs(px_open, diff)
                    cost = diff * px_eff + fee
                    if diff > 0 and cost > cash:
                        # Scale down if insufficient cash
                        affordable = int(max(0, (cash - fee)//px_eff))
                        diff = min(diff, affordable)
                        px_eff, fee = apply_costs(px_open, diff)
                        cost = diff * px_eff + fee
                    cash -= cost
                    pos[s] += diff

                    # Save ticket
                    side = "BUY" if diff>0 else "SELL"
                    tickets.append({
                        "date": str(next_dt.date()),
                        "symbol": s,
                        "side": side,
                        "shares": int(diff),
                        "price_eff": float(px_eff),
                        "fee": float(fee)
                    })
    # Performance stats
    eq = equity.dropna()
    rets = eq.pct_change().dropna()
    cagr = (eq.iloc[-1]/eq.iloc[0])**(252/len(eq)) - 1 if len(eq)>252 else np.nan
    sharpe = np.sqrt(252)*rets.mean()/rets.std() if rets.std()>0 else np.nan
    dd = (eq/eq.cummax()-1).min()

    return {
        "equity_curve": eq,
        "stats": {
            "start": str(eq.index[0].date()),
            "end": str(eq.index[-1].date()),
            "final_equity": float(eq.iloc[-1]),
            "CAGR": float(cagr) if pd.notna(cagr) else None,
            "Sharpe": float(sharpe) if pd.notna(sharpe) else None,
            "MaxDrawdown": float(dd)
        },
        "tickets": tickets
    }

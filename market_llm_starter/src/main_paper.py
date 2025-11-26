# src/main_paper.py
import os, time
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
from .config import Config
from .broker_alpaca import get_clients, get_daily_history
from .strategy_ml import compute_features_today, predict_signals
from .order_utils import submit_safe, send_alert, log_line
from .news_fetcher import fetch_news_for_universe

def run_paper_trading():
    cfg = Config()
    handles = get_clients()
    trading, dc = handles.trading, handles.data

    # --- Step 1: fetch latest OHLCV (night-before / recent)
    data = get_daily_history(dc, cfg.symbols, start=cfg.start)
    if not data:
        log_line("No market data; aborting")
        return

    # --- Step 2: compute feature rows and model signals (using model trained on historical)
    feat_today = compute_features_today(data)
    if feat_today.empty:
        log_line("No features for today; aborting")
        return
    preds, probs = predict_signals(feat_today, prob_thresh=0.55)

    # --- Step 3: fetch news 1 hour before open (this code can run earlier; here combined)
    news = fetch_news_for_universe(cfg.symbols, lookback_hours=12)
    # adjust signals: if strong negative news and weak model prob, downgrade; if strong positive and model weak, upgrade
    adjusted = preds.copy()
    for sym in preds.index:
        ns = news.get(sym, {"score":0, "count":0})["score"]
        p = probs.loc[sym]
        if ns < -0.6 and p < 0.6:
            adjusted[sym] = 0
        elif ns > 0.6 and p > 0.52:
            adjusted[sym] = 1

    # --- Step 4: compute targets & decide orders
    acct = trading.get_account()
    acct_equity = float(acct.portfolio_value)
    cur_pos = {p.symbol: int(float(p.qty)) for p in trading.get_all_positions()}
    per_name_cash = acct_equity * cfg.risk_per_trade
    max_slots = cfg.max_positions

    # rank buys by model prob and news influence
    buy_candidates = [s for s in adjusted.index if adjusted.loc[s]==1]
    buy_candidates = sorted(buy_candidates, key=lambda s: (probs.loc[s], news.get(s,{"score":0})["score"]), reverse=True)[:max_slots]

    orders = []
    for s in buy_candidates:
        if s in cur_pos and cur_pos[s] > 0:
            continue
        px = float(feat_today.loc[feat_today["Symbol"]==s, "Close"].values[0])
        qty = int(per_name_cash // px)
        if qty > 0:
            orders.append((s, "buy", qty))
    # sells: if we hold and adjusted says 0 -> sell all
    for s, q in cur_pos.items():
        if adjusted.get(s,0) == 0 and q>0:
            orders.append((s, "sell", q))

    # safety: do not exceed overall exposure
    max_gross = 0.6 * acct_equity
    # compute current exposure
    current_exposure = sum([float(trading.get_latest_trade(sym).price) * qty for sym, qty in cur_pos.items()]) if cur_pos else 0.0

    final_orders = []
    for sym, side, qty in orders:
        # quick check
        if side=="buy":
            notional = float(trading.get_latest_trade(sym).price) * qty
            if current_exposure + notional > max_gross:
                log_line(f"Skipping {sym} buy; would exceed gross cap")
                continue
        final_orders.append((sym, side, qty))

    # --- Step 5: submit orders (safe wrapper)
    submitted = []
    for sym, side, qty in final_orders:
        res = submit_safe(trading, side, sym, qty, account_equity=acct_equity, min_notional=100, max_per_symbol=0.4)
        submitted.append({"sym":sym, "side":side, "qty":qty, "result": res})
        time.sleep(0.5)
    # log summary
    log_line(f"Trading run done. Orders attempted: {len(final_orders)}. Submitted: {len([r for r in submitted if r['result'].get('ok')])}")
    print("Done; check logs/artifacts for details")

if __name__ == "__main__":
    run_paper_trading()

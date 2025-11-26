# src/daily_job.py
"""
Daily job that produces trade orders and submits them (paper) safely.

How to use:
  - Keep DRY_RUN=true in .env while testing.
  - Schedule this to run in the morning (e.g. 08:30 or 09:31 ET) with Task Scheduler.
  - This script will refuse to run more than once for the same market day.
"""

import os
import time
import json
from datetime import datetime, date, timedelta
from pathlib import Path
from dotenv import load_dotenv

# load environment
load_dotenv()

# Local modules
from .config import Config
from .broker_alpaca import get_clients, get_daily_history
from .strategy_ml import compute_features_today, predict_signals
from .order_utils import submit_safe, send_alert, log_line
from .news_fetcher import fetch_news_for_universe

# Paths
ART = Path("artifacts"); ART.mkdir(exist_ok=True, parents=True)
LOGDIR = Path("logs"); LOGDIR.mkdir(exist_ok=True, parents=True)
LAST_RUN = ART / "last_run.json"

def _already_ran_for_market_date(mkt_date: str) -> bool:
    if not LAST_RUN.exists():
        return False
    try:
        j = json.loads(LAST_RUN.read_text())
        return j.get("market_date") == mkt_date
    except Exception:
        return False

def _mark_ran(mkt_date: str, summary: dict):
    LAST_RUN.write_text(json.dumps({"market_date": mkt_date, "summary": summary}, indent=2))

def market_date_from_bars(data: dict) -> str | None:
    # find latest common date among symbols (naive: use max of last index)
    dates = []
    for df in data.values():
        if df is None or df.empty:
            continue
        # index is pandas Timestamp
        try:
            d = df.index[-1]
            dates.append(pd_timestamp_to_date_str(d))
        except Exception:
            continue
    if not dates:
        return None
    # choose the most common or max
    return max(dates)

def pd_timestamp_to_date_str(ts):
    # ts may be pandas.Timestamp or datetime
    try:
        return ts.date().isoformat()
    except Exception:
        return datetime.fromtimestamp(float(ts)).date().isoformat()

def adjust_signals_with_news(preds, probs, news_scores, news_threshold=0.6):
    """
    Conservative adjustments:
      - if news strongly negative (< -news_threshold) and model prob weak (<0.6) -> force 0
      - if news strongly positive (> news_threshold) and model prob moderately positive (>0.52) -> force 1
    """
    adjusted = preds.copy()
    for sym in preds.index:
        ns = news_scores.get(sym, {}).get("score", 0.0)
        p = float(probs.loc[sym]) if sym in probs.index else 0.0
        if ns < -news_threshold and p < 0.6:
            adjusted[sym] = 0
        elif ns > news_threshold and p > 0.52:
            adjusted[sym] = 1
    return adjusted

def compute_target_orders(cfg: Config, feat_today, preds, probs, trading_client, current_positions, news):
    """Return list of (sym, side, qty) after sizing & safety checks."""
    acct = trading_client.get_account()
    acct_equity = float(acct.portfolio_value)
    per_name_cash = acct_equity * cfg.risk_per_trade
    max_slots = cfg.max_positions

    # rank candidates (prob, news)
    cand = [s for s in preds.index if preds.loc[s] == 1]
    cand = sorted(cand, key=lambda s: (float(probs.loc[s]), news.get(s, {"score": 0})["score"]), reverse=True)[:max_slots]

    orders = []
    for sym in cand:
        # skip if already long
        if sym in current_positions and current_positions[sym] > 0:
            continue
        # price proxy
        try:
            px = float(feat_today.loc[feat_today["Symbol"] == sym, "Close"].values[0])
        except Exception:
            px = None
        if not px or px <= 0:
            continue
        qty = int(per_name_cash // px)
        if qty <= 0:
            continue
        orders.append((sym, "buy", qty))

    # sells: close names we currently hold if model suggests 0
    for sym, qty in current_positions.items():
        if qty > 0 and preds.get(sym, 0) == 0:
            orders.append((sym, "sell", qty))

    return orders

def run_once():
    cfg = Config()
    # Get clients
    handles = get_clients()
    trading, data_client = handles.trading, handles.data

    # 1) Pull most recent daily bars for the universe
    data = get_daily_history(data_client, cfg.symbols, start=cfg.start)
    if not data:
        log_line("daily_job: no market data returned; aborting")
        send_alert("daily_job: no market data returned; aborting")
        return

    # Determine market date (last-night data)
    # use symbol with most dates; fallback to today-1
    try:
        # pick first non-empty df and get last date
        any_df = next(df for df in data.values() if df is not None and not df.empty)
        last_date = any_df.index[-1].date()
        market_date = last_date.isoformat()
    except Exception:
        market_date = (date.today() - timedelta(days=1)).isoformat()

    # Idempotency: don't run twice for same market date
    if _already_ran_for_market_date(market_date):
        msg = f"daily_job: already ran for market_date={market_date}; exiting."
        log_line(msg)
        return

    # 2) Build features and get model predictions
    feat_today = compute_features_today(data)
    if feat_today.empty:
        log_line("daily_job: no features computed; aborting")
        send_alert("daily_job: no features computed; aborting")
        return

    preds, probs = predict_signals(feat_today, prob_thresh=0.55)
    # preds: Series index symbols -> 0/1 ; probs: Series index symbols -> probability

    # 3) Fetch news (recent window) and compute symbol-level sentiment
    # We run this here; if you schedule a separate pre-open news job, it's fine too.
    news = fetch_news_for_universe(cfg.symbols, lookback_hours=12)

    # 4) Adjust signals conservatively with news
    adjusted = adjust_signals_with_news(preds, probs, news, news_threshold=0.6)

    # 5) Compute current positions
    cur_pos = {p.symbol: int(float(p.qty)) for p in trading.get_all_positions()}

    # 6) Compute candidate orders
    raw_orders = compute_target_orders(cfg, feat_today, adjusted, probs, trading, cur_pos, news)

    # 7) Exposure cap check (max gross exposure fraction)
    acct = trading.get_account()
    acct_equity = float(acct.portfolio_value)
    max_gross = 0.6 * acct_equity  # configurable
    # compute current exposure
    current_exposure = 0.0
    for s, q in cur_pos.items():
        if q <= 0: continue
        try:
            price = float(trading.get_latest_trade(s).price)
            current_exposure += price * q
        except Exception:
            pass

    final_orders = []
    for sym, side, qty in raw_orders:
        if side == "buy":
            try:
                price = float(trading.get_latest_trade(sym).price)
                notional = price * qty
            except Exception:
                notional = 0.0
            if current_exposure + notional > max_gross:
                log_line(f"daily_job: skipping {sym} buy -> would exceed gross cap")
                continue
        final_orders.append((sym, side, qty))

    # 8) Submit orders using safe wrapper
    submitted = []
    for sym, side, qty in final_orders:
        res = submit_safe(trading, side, sym, qty, account_equity=acct_equity, min_notional=100, max_per_symbol=0.4)
        submitted.append({"sym": sym, "side": side, "qty": qty, "result": res})
        time.sleep(0.5)

    # 9) Summarize and persist
    summary = {
        "market_date": market_date,
        "timestamp": datetime.utcnow().isoformat(),
        "target_orders": final_orders,
        "submitted": submitted,
        "acct_equity": acct_equity,
        "current_exposure": current_exposure
    }
    _mark_ran(market_date, summary)
    logfile = ART / f"daily_job_{market_date}.json"
    logfile.write_text(json.dumps(summary, indent=2))
    log_line(f"daily_job: finished for market_date={market_date}, orders_attempted={len(final_orders)}, orders_submitted={len([s for s in submitted if s['result'].get('ok')])}")
    # notify
    send_alert(f"daily_job completed for {market_date}: attempted={len(final_orders)}, submitted={len([s for s in submitted if s['result'].get('ok')])}")

if __name__ == "__main__":
    # guard: run only on weekdays by default (market days)
    today_local = datetime.now().date()
    if today_local.weekday() >= 5:
        log_line("daily_job: weekend. exiting.")
    else:
        run_once()

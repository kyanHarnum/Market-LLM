# src/broker_alpaca.py
import os
from dataclasses import dataclass
from typing import Dict, List
import pandas as pd
from dotenv import load_dotenv
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.data.historical.stock import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame

load_dotenv()

@dataclass
class AlpacaHandles:
    trading: TradingClient
    data: StockHistoricalDataClient

def get_clients() -> AlpacaHandles:
    key = os.getenv("ALPACA_API_KEY_ID"); sec = os.getenv("ALPACA_API_SECRET_KEY")
    trading = TradingClient(key, sec, paper=True)
    data = StockHistoricalDataClient(key, sec)
    return AlpacaHandles(trading=trading, data=data)

def get_daily_history(dc: StockHistoricalDataClient, symbols: List[str], start: str | None = None) -> Dict[str, pd.DataFrame]:
    req = StockBarsRequest(symbol_or_symbols=symbols, timeframe=TimeFrame.Day, start=start)
    resp = dc.get_stock_bars(req)
    out = {}
    for sym, bars in resp.data.items():
        if not bars: continue
        rows = []
        for b in bars:
            ts = pd.Timestamp(b.timestamp)  # pandas Timestamp
            if ts.tz is not None:
                ts = ts.tz_convert(None)
            rows.append({
                "Date": ts,
                "Open": float(b.open),
                "High": float(b.high),
                "Low": float(b.low),
                "Close": float(b.close),
                "Volume": int(b.volume)
            })
        df = pd.DataFrame(rows).set_index("Date").sort_index()
        out[sym] = df
    return out

def list_positions(trading: TradingClient):
    poss = trading.get_all_positions()
    return {p.symbol: int(float(p.qty)) for p in poss}

def submit_market_order(trading: TradingClient, symbol: str, qty: int, side: str):
    mo = MarketOrderRequest(symbol=symbol, qty=qty, side=OrderSide.BUY if side=="buy" else OrderSide.SELL, time_in_force=TimeInForce.DAY)
    return trading.submit_order(mo)

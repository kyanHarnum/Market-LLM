# src/order_utils.py
import os
import datetime
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce

from src.config import Config

# load keys
cfg = Config()
client = TradingClient(cfg.alpaca_key, cfg.alpaca_secret, paper=cfg.use_paper)

LOG_FILE = "logs/trade_log.txt"
os.makedirs("logs", exist_ok=True)


def log_line(msg: str):
    """Write a timestamped line to logs/trade_log.txt"""
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a") as f:
        f.write(f"[{ts}] {msg}\n")
    print(msg)


def send_alert(msg: str):
    """Send alert (currently just prints + logs)."""
    log_line("ALERT: " + msg)


def submit_safe(symbol: str, qty: int, side: str):
    """
    Submit a safe market order.
    side = 'buy' or 'sell'
    """
    try:
        order_side = OrderSide.BUY if side.lower() == "buy" else OrderSide.SELL
        order = MarketOrderRequest(
            symbol=symbol,
            qty=qty,
            side=order_side,
            time_in_force=TimeInForce.DAY
        )
        response = client.submit_order(order)

        log_line(f"ORDER SUBMITTED: {side.upper()} {qty} {symbol} | id={response.id}")

        return response

    except Exception as e:
        send_alert(f"ORDER FAILED for {symbol}: {e}")
        return None

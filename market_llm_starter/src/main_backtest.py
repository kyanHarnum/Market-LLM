import os, json
from .config import Config
from .data import fetch_history
from .backtest import vectorized_backtest
from .report import save_report
from .llm_ticket import render_trade_ticket

def run():
    cfg = Config()
    data = fetch_history(cfg.symbols, cfg.start, cfg.end)
    result = vectorized_backtest(data, cfg)

    out_dir = "artifacts"
    save_report(result, out_dir)

    # Create one sample "trade ticket" using the last ticket if exists
    if result["tickets"]:
        last = result["tickets"][-1]
        sample = {
            "symbol": last["symbol"],
            "action": last["side"],
            "entry_price": last["price_eff"],
            "shares": last["shares"],
            "risk_perc": cfg.risk_per_trade
        }
        ticket_txt = render_trade_ticket(sample)
        with open(os.path.join(out_dir, "sample_trade_ticket.txt"), "w") as f:
            f.write(ticket_txt)

    print("Done. See artifacts/ for outputs.")

if __name__ == "__main__":
    run()

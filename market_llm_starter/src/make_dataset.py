# src/make_dataset.py
from pathlib import Path
import pandas as pd
from .features import add_indicators
from dotenv import load_dotenv
from .config import Config
load_dotenv()

IN = Path("data/ohlcv.parquet")
OUT = Path("data/train.parquet")
def run():
    cfg = Config()
    if not IN.exists():
        print("No input parquet at", IN)
        return
    df = pd.read_parquet(IN)
    rows = []
    for sym, g in df.groupby("Symbol"):
        g = g.sort_values("Date").set_index("Date")
        f = add_indicators(g)
        if f.empty:
            continue
        # label next-day return
        f["y_ret1"] = f["Close"].pct_change().shift(-1)
        f["Symbol"] = sym
        rows.append(f.reset_index())
    if not rows:
        print("No features created")
        return
    out = pd.concat(rows, ignore_index=True).dropna()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT, index=False)
    print("Saved dataset", OUT, "rows=", len(out))

if __name__ == "__main__":
    run()

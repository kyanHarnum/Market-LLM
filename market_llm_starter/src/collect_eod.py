# src/collect_eod.py
from pathlib import Path
import os, pandas as pd
from datetime import datetime
from .config import Config
from .data import fetch_history
from dotenv import load_dotenv
import os

load_dotenv()

OUT = Path("data"); OUT.mkdir(exist_ok=True)
FILE = OUT / "ohlcv.parquet"

def run():
    cfg = Config()
    # Pull full history on first run; afterwards we’ll just refresh recent window
    hist = fetch_history(cfg.symbols, start=cfg.start, end=cfg.end)

    # Stack into one table with a Symbol column
    frames = []
    for s, df in hist.items():
        df2 = df.copy()
        df2["Symbol"] = s
        df2 = df2.reset_index().rename(columns={"index": "Date"})
        frames.append(df2)
    all_df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()

    # If file exists, merge (keeping newest per (Date,Symbol))
    if FILE.exists():
        old = pd.read_parquet(FILE)
        all_df = pd.concat([old, all_df], ignore_index=True)\
                   .sort_values(["Symbol","Date"])\
                   .drop_duplicates(["Symbol","Date"], keep="last")

    all_df.to_parquet(FILE, index=False)
    print(f"Saved {len(all_df)} rows to {FILE}")

if __name__ == "__main__":
    run()

import pandas as pd, yfinance as yf
from typing import Dict, List, Optional

WANTED = ["Open", "High", "Low", "Close", "Volume"]

def _flatten_ohlcv(df: pd.DataFrame) -> pd.DataFrame:
    # yfinance can return MultiIndex like ('Close','SPY'). Force single-level.
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [str(c[0]).title() for c in df.columns]
    else:
        df.columns = [str(c).title() for c in df.columns]
    # Keep only standard OHLCV cols, drop dupes, coerce numeric
    df = df[[c for c in WANTED if c in df.columns]].copy()
    df = df.loc[:, ~df.columns.duplicated()]
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.dropna()

def fetch_history(symbols: List[str], start: str, end: Optional[str]) -> Dict[str, pd.DataFrame]:
    data: Dict[str, pd.DataFrame] = {}
    for s in symbols:
        raw = yf.download(
            s,
            start=start,
            end=end,
            auto_adjust=True,
            progress=False,
            group_by="column",     # <- prevents MultiIndex in many cases
        )
        data[s] = _flatten_ohlcv(raw)
    return data

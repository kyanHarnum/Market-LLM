import pandas as pd
import numpy as np

def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window).mean()

def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    close = pd.Series(close).astype(float)
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period).mean()
    loss = (-delta.clip(upper=0)).rolling(period).mean()
    rs = gain / (loss + 1e-12)
    return 100 - (100 / (1 + rs))

def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    high  = pd.Series(high).astype(float)
    low   = pd.Series(low).astype(float)
    close = pd.Series(close).astype(float)
    prev_close = close.shift(1)
    tr = pd.concat([
        (high - low).abs(),
        (high - prev_close).abs(),
        (low  - prev_close).abs()
    ], axis=1).max(axis=1)
    return tr.rolling(period).mean()

def _ensure_single_level(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = [str(c[0]).title() for c in df.columns]
        df = df.loc[:, ~df.columns.duplicated()]
    return df

def _col_series(df: pd.DataFrame, name: str) -> pd.Series:
    col = df[name]
    if isinstance(col, pd.DataFrame):
        col = col.iloc[:, 0]
    return pd.Series(col).astype(float)

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = _ensure_single_level(df.copy())

    c = _col_series(out, "Close")
    h = _col_series(out, "High")
    l = _col_series(out, "Low")

    out["SMA20"]  = sma(c, 20)
    out["SMA100"] = sma(c, 100)
    out["RSI14"]  = rsi(c, 14)

    atr14 = atr(h, l, c, 14)
    out["ATR14"]  = atr14
    out["ATR_pct"] = (atr14 / c) * 100.0

    return out.dropna()

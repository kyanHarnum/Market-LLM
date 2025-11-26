import pandas as pd

def signal_rules(feat: pd.DataFrame, atr_threshold_pct: float) -> pd.Series:
    long_cond = (feat["SMA20"] > feat["SMA100"]) & (feat["RSI14"].between(45,65)) & (feat["ATR_pct"] > atr_threshold_pct)
    # Signals: +1 long, 0 flat
    return long_cond.astype(int)

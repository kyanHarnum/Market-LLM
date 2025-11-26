# src/strategy_ml.py
from pathlib import Path
import pandas as pd, joblib, json
from .features import add_indicators

FEATS_JSON = Path("artifacts/features.json")
MODEL = Path("artifacts/model_gb.pkl")

BASE = ["SMA20","SMA100","RSI14","ATR14","ATR_pct"]

def add_simple_returns(df: pd.DataFrame, N=5):
    for k in range(1, N+1):
        df[f"ret_{k}"] = df.groupby("Symbol")["Close"].pct_change(k)
    return df

def build_features_for_training(df: pd.DataFrame):
    df2 = df.copy()
    df2 = df2.sort_values(["Symbol","Date"])
    # compute indicators per symbol; df contains Symbol column
    frames = []
    for sym, g in df2.groupby("Symbol"):
        g = g.set_index("Date")
        f = add_indicators(g)
        if f.empty: continue
        f["Symbol"] = sym
        frames.append(f.reset_index())
    if not frames:
        raise RuntimeError("No feature frames")
    big = pd.concat(frames, ignore_index=True)
    big = add_simple_returns(big, N=5).dropna()
    feature_cols = BASE + [c for c in big.columns if c.startswith("ret_")]
    X = big[feature_cols].copy()
    y = (big["y_ret1"] > 0).astype(int)
    return X, y, feature_cols

def compute_features_today(data: dict):
    rows = []
    for s, df in data.items():
        if df is None or df.empty: continue
        f = add_indicators(df.copy())
        if f.empty: continue
        # compute returns relative to last N days (no leakage)
        for k in range(1,6):
            f[f"ret_{k}"] = f["Close"].pct_change(k)
        last = f.iloc[-1].copy()
        last["Symbol"] = s
        rows.append(last)
    if not rows: return pd.DataFrame()
    return pd.DataFrame(rows)

def predict_signals(feat_today: pd.DataFrame, prob_thresh=0.55):
    if not MODEL.exists() or not FEATS_JSON.exists():
        raise RuntimeError("Model or feature list missing")
    model = joblib.load(MODEL)
    want = json.loads(FEATS_JSON.read_text())["feature_cols"]
    mat = pd.DataFrame(index=feat_today.index)
    for col in want:
        mat[col] = feat_today.get(col, 0.0)
    X = mat.fillna(0.0).to_numpy()
    proba = model.predict_proba(X)[:,1]
    preds = (proba >= prob_thresh).astype(int)
    idx = feat_today["Symbol"].tolist() if "Symbol" in feat_today.columns else list(feat_today.index)
    # also return probabilities if useful
    return pd.Series(preds, index=idx), pd.Series(proba, index=idx)

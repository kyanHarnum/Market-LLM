import joblib, pandas as pd, numpy as np, json
from pathlib import Path
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import roc_auc_score
from sklearn.ensemble import GradientBoostingClassifier
from .strategy_ml import build_features_for_training

DATA = Path("data/train.parquet")
MODEL = Path("artifacts/model_gb.pkl")
FEATS = Path("artifacts/features.json")

# ---- feature engineering helpers (must match inference) ----
def add_simple_returns(df: pd.DataFrame, N=5) -> pd.DataFrame:
    # per-symbol returns to avoid leakage across names
    for k in range(1, N+1):
        df[f"ret_{k}"] = df.groupby("Symbol")["Close"].pct_change(k)
    return df

BASE_FEATURES = ["SMA20","SMA100","RSI14","ATR14","ATR_pct"]

def build_feature_matrix(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, list[str]]:
    df = add_simple_returns(df, N=5).dropna()
    feature_cols = BASE_FEATURES + [c for c in df.columns if c.startswith("ret_")]
    X = df[feature_cols].copy()
    y = (df["y_ret1"] > 0).astype(int)
    return X, y, feature_cols

def run():
    if not DATA.exists():
        print("Missing", DATA); return
    df = pd.read_parquet(DATA)
    X, y, feature_cols = build_features_for_training(df)  # we will create this in strategy_ml
    tscv = TimeSeriesSplit(n_splits=5)
    best, best_auc = None, -1
    for tr, te in tscv.split(X):
        clf = GradientBoostingClassifier()
        clf.fit(X.iloc[tr], y.iloc[tr])
        auc = roc_auc_score(y.iloc[te], clf.predict_proba(X.iloc[te])[:,1])
        if auc > best_auc:
            best_auc, best = auc, clf
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, MODEL)
    FEATS.write_text(json.dumps({"feature_cols": feature_cols}, indent=2))
    print("Saved", MODEL, "CV AUC=", best_auc, "features saved to", FEATS)

if __name__ == "__main__":
    run()

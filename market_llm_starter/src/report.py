import pandas as pd, matplotlib.pyplot as plt, json, os

def save_report(result: dict, out_dir: str):
    os.makedirs(out_dir, exist_ok=True)
    eq = result["equity_curve"]
    stats = result["stats"]
    # Equity curve
    plt.figure()
    eq.plot(title="Equity Curve")
    plt.tight_layout()
    plt.savefig(f"{out_dir}/equity_curve.png", dpi=150)
    plt.close()

    # JSON stats
    with open(f"{out_dir}/backtest_report.json","w") as f:
        json.dump(stats, f, indent=2)

    # Tickets CSV
    pd.DataFrame(result["tickets"]).to_csv(f"{out_dir}/trade_tickets.csv", index=False)

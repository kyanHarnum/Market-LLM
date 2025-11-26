from dataclasses import dataclass, field

@dataclass
class Config:
    symbols: list[str] = field(default_factory=lambda: ["SPY","QQQ","AAPL","MSFT","NVDA"])
    start: str = "2015-01-01"
    end: str | None = None  # None = today
    atr_threshold_pct: float = 0.8
    risk_per_trade: float = 0.01   # 1% of equity
    initial_equity: float = 100000.0
    slippage_bps: float = 2.0      # 2 bps ~ 0.02%
    fee_per_share: float = 0.005
    max_positions: int = 5

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class BacktestRequest(BaseModel):
    strategy_name: str
    timeframe: str = "H1"
    start_date: datetime
    end_date: datetime
    initial_balance: float = Field(10000.0, gt=0)
    risk_per_trade_pct: float = Field(0.5, gt=0, le=5.0)
    spread_pips: float = Field(3.0, ge=0)
    slippage_pips: float = Field(1.0, ge=0)
    commission_per_lot: float = Field(0.0, ge=0)
    walk_forward: bool = False
    walk_forward_windows: int = 5
    monte_carlo_runs: int = 0  # 0 = skip Monte Carlo


class MonteCarloResult(BaseModel):
    percentile_5_final_equity: float
    percentile_25_final_equity: float
    percentile_50_final_equity: float
    percentile_75_final_equity: float
    percentile_95_final_equity: float
    probability_of_ruin: float
    avg_max_drawdown: float
    worst_max_drawdown: float


class BacktestResponse(BaseModel):
    id: str
    strategy_name: str
    timeframe: str
    start_date: datetime
    end_date: datetime

    # Trades
    total_trades: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int

    # Performance
    win_rate: float
    profit_factor: float
    sharpe_ratio: Optional[float]
    sortino_ratio: Optional[float]
    calmar_ratio: Optional[float]
    max_drawdown_pct: float
    max_drawdown_usd: float

    # PnL
    total_pnl_pips: float
    total_pnl_pct: float
    avg_win_pips: float
    avg_loss_pips: float
    avg_rr_realized: float
    expectancy_pips: float

    # Config
    spread_pips: float
    slippage_pips: float

    # Monte Carlo (optional)
    monte_carlo: Optional[MonteCarloResult]

    # Trade list
    trades: Optional[List[Dict[str, Any]]] = None
    equity_curve: Optional[List[Dict[str, Any]]] = None

    status: str
    created_at: datetime

    class Config:
        from_attributes = True

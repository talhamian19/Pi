from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from datetime import datetime


class EquityCurvePoint(BaseModel):
    timestamp: datetime
    equity: float
    drawdown: float
    cumulative_pips: float


class StrategyStats(BaseModel):
    strategy_name: str
    total_signals: int
    wins: int
    losses: int
    win_rate: float
    avg_confidence: float
    total_pips: float
    expectancy: float
    profit_factor: float
    sharpe: Optional[float]
    avg_rr: float


class SessionStats(BaseModel):
    session: str
    signals: int
    win_rate: float
    avg_pips: float
    best_strategy: str


class DrawdownPeriod(BaseModel):
    start: datetime
    end: Optional[datetime]
    depth_pct: float
    duration_days: float


class AnalyticsSummary(BaseModel):
    # Overview
    total_signals: int
    active_signals: int
    total_trades: int
    paper_trades: int
    live_trades: int

    # Performance
    win_rate: float
    profit_factor: float
    sharpe_ratio: Optional[float]
    sortino_ratio: Optional[float]
    expectancy_pips: float
    expectancy_pct: float

    # PnL
    total_pips: float
    total_pct: float
    avg_win_pips: float
    avg_loss_pips: float
    best_trade_pips: float
    worst_trade_pips: float
    avg_rr_realized: float

    # Risk
    max_drawdown_pct: float
    max_drawdown_pips: float
    current_drawdown_pct: float
    consecutive_losses: int
    consecutive_wins: int

    # By strategy
    strategy_breakdown: List[StrategyStats]

    # By session
    session_breakdown: List[SessionStats]

    # Equity curve
    equity_curve: List[EquityCurvePoint]

    # Recent drawdowns
    drawdown_periods: List[DrawdownPeriod]

    # Period
    period_start: Optional[datetime]
    period_end: Optional[datetime]
    last_updated: datetime


class MarketConditions(BaseModel):
    regime: str
    trend_direction: str
    volatility_level: str
    session: str
    atr: float
    rsi: float
    adx: float
    spread: float
    is_news_window: bool
    next_event: Optional[str]
    dxy_trend: Optional[str]
    timestamp: datetime

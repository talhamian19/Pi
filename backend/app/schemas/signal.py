from pydantic import BaseModel, Field, UUID4
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class SignalDirection(str, Enum):
    buy = "BUY"
    sell = "SELL"
    no_trade = "NO_TRADE"


class SignalStatus(str, Enum):
    active = "active"
    hit_tp = "hit_tp"
    hit_sl = "hit_sl"
    expired = "expired"
    cancelled = "cancelled"
    partial_tp = "partial_tp"


class SignalOutcome(str, Enum):
    win = "win"
    loss = "loss"
    breakeven = "breakeven"
    pending = "pending"


class SignalCreate(BaseModel):
    direction: SignalDirection
    timeframe: str
    strategy_name: str
    entry_price: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)
    take_profit_1: float = Field(..., gt=0)
    take_profit_2: Optional[float] = None
    take_profit_3: Optional[float] = None
    risk_reward_ratio: float = Field(..., gt=0)
    confidence_score: float = Field(..., ge=0, le=100)
    reasoning: Optional[str] = None
    conditions_met: Optional[List[str]] = None
    is_paper: bool = True


class SignalUpdate(BaseModel):
    status: Optional[SignalStatus] = None
    outcome: Optional[SignalOutcome] = None
    exit_price: Optional[float] = None
    pnl_pips: Optional[float] = None
    pnl_pct: Optional[float] = None
    entry_fill_price: Optional[float] = None
    entry_filled: Optional[bool] = None


class SignalResponse(BaseModel):
    id: UUID4
    direction: str
    timeframe: str
    strategy_name: str
    entry_price: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: Optional[float]
    take_profit_3: Optional[float]
    risk_reward_ratio: float
    confidence_score: float
    ml_score: Optional[float]
    signal_quality: Optional[str]
    market_regime: Optional[str]
    session: Optional[str]
    htf_bias: Optional[str]
    rsi_value: Optional[float]
    adx_value: Optional[float]
    status: str
    outcome: str
    reasoning: Optional[str]
    conditions_met: Optional[List[Any]]
    is_paper: bool
    generated_at: datetime
    exit_price: Optional[float]
    pnl_pips: Optional[float]
    pnl_pct: Optional[float]

    class Config:
        from_attributes = True


class SignalListResponse(BaseModel):
    signals: List[SignalResponse]
    total: int
    page: int
    per_page: int
    pages: int

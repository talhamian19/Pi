from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, Text, Enum, JSON
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
import enum
from app.db.base import Base


class SignalDirection(str, enum.Enum):
    buy = "BUY"
    sell = "SELL"
    no_trade = "NO_TRADE"


class SignalStatus(str, enum.Enum):
    active = "active"
    hit_tp = "hit_tp"
    hit_sl = "hit_sl"
    expired = "expired"
    cancelled = "cancelled"
    partial_tp = "partial_tp"


class SignalOutcome(str, enum.Enum):
    win = "win"
    loss = "loss"
    breakeven = "breakeven"
    pending = "pending"


class TimeFrame(str, enum.Enum):
    m1 = "M1"
    m5 = "M5"
    m15 = "M15"
    h1 = "H1"
    h4 = "H4"
    d1 = "D1"


class Signal(Base):
    __tablename__ = "signals"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Core Signal Data
    direction = Column(Enum(SignalDirection), nullable=False)
    timeframe = Column(Enum(TimeFrame), nullable=False)
    strategy_name = Column(String(100), nullable=False)
    strategy_version = Column(String(20), default="1.0")

    # Price Levels
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit_1 = Column(Float, nullable=False)
    take_profit_2 = Column(Float, nullable=True)
    take_profit_3 = Column(Float, nullable=True)
    trailing_stop = Column(Boolean, default=False)

    # Risk Metrics
    risk_reward_ratio = Column(Float, nullable=False)
    pip_risk = Column(Float, nullable=True)
    pip_target = Column(Float, nullable=True)
    atr_at_signal = Column(Float, nullable=True)

    # AI Scoring
    confidence_score = Column(Float, nullable=False)  # 0-100
    ml_score = Column(Float, nullable=True)
    rule_score = Column(Float, nullable=True)
    signal_quality = Column(String(20), nullable=True)  # A/B/C/D grade

    # Market Context
    market_regime = Column(String(50), nullable=True)  # trending/ranging/volatile
    session = Column(String(50), nullable=True)  # london/new_york/asian/overlap
    htf_bias = Column(String(20), nullable=True)  # bullish/bearish/neutral
    vix_level = Column(Float, nullable=True)
    dxy_value = Column(Float, nullable=True)

    # Technical Indicators at signal time
    rsi_value = Column(Float, nullable=True)
    macd_signal = Column(Float, nullable=True)
    adx_value = Column(Float, nullable=True)
    bb_position = Column(Float, nullable=True)  # % within BB
    ema_alignment = Column(Boolean, nullable=True)

    # Signal Lifecycle
    status = Column(Enum(SignalStatus), default=SignalStatus.active)
    outcome = Column(Enum(SignalOutcome), default=SignalOutcome.pending)
    entry_filled = Column(Boolean, default=False)
    entry_fill_price = Column(Float, nullable=True)
    exit_price = Column(Float, nullable=True)
    pnl_pips = Column(Float, nullable=True)
    pnl_pct = Column(Float, nullable=True)

    # Timestamps
    generated_at = Column(DateTime(timezone=True), server_default=func.now())
    entry_time = Column(DateTime(timezone=True), nullable=True)
    exit_time = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Reasoning
    reasoning = Column(Text, nullable=True)
    conditions_met = Column(JSON, nullable=True)   # list of conditions that triggered

    # Paper vs Live
    is_paper = Column(Boolean, default=True)

    # Position sizing
    suggested_lots = Column(Float, nullable=True)
    account_risk_pct = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
from app.db.base import Base


class StrategyConfig(Base):
    __tablename__ = "strategy_configs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    is_enabled = Column(Boolean, default=True)
    weight = Column(Float, default=1.0)  # ensemble weight
    parameters = Column(JSON, nullable=True)
    timeframes = Column(JSON, nullable=True)  # enabled timeframes
    sessions = Column(JSON, nullable=True)    # enabled sessions

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class StrategyPerformance(Base):
    __tablename__ = "strategy_performance"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    strategy_name = Column(String(100), nullable=False, index=True)
    period = Column(String(20), nullable=False)  # daily/weekly/monthly

    total_signals = Column(Integer, default=0)
    wins = Column(Integer, default=0)
    losses = Column(Integer, default=0)
    win_rate = Column(Float, nullable=True)
    avg_confidence = Column(Float, nullable=True)
    total_pips = Column(Float, nullable=True)
    expectancy = Column(Float, nullable=True)
    profit_factor = Column(Float, nullable=True)
    sharpe = Column(Float, nullable=True)

    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class MarketRegime(Base):
    __tablename__ = "market_regimes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False)

    regime = Column(String(50), nullable=False)   # trending_up/trending_down/ranging/volatile
    atr_value = Column(Float, nullable=True)
    adx_value = Column(Float, nullable=True)
    volatility_percentile = Column(Float, nullable=True)  # 0-100
    trend_strength = Column(Float, nullable=True)

    # Session context
    session = Column(String(50), nullable=True)
    is_news_window = Column(Boolean, default=False)
    next_major_event = Column(String(200), nullable=True)
    hours_to_event = Column(Float, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

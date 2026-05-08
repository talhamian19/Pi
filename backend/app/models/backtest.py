from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, Enum, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
import enum
from app.db.base import Base


class BacktestStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class BacktestRun(Base):
    __tablename__ = "backtest_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    strategy_name = Column(String(100), nullable=False)
    strategy_version = Column(String(20), default="1.0")
    timeframe = Column(String(10), nullable=False)

    # Date range
    start_date = Column(DateTime(timezone=True), nullable=False)
    end_date = Column(DateTime(timezone=True), nullable=False)
    is_walk_forward = Column(Boolean, default=False)
    is_out_of_sample = Column(Boolean, default=False)

    # Config used
    config = Column(JSON, nullable=True)

    # Performance Metrics
    total_trades = Column(Integer, default=0)
    winning_trades = Column(Integer, default=0)
    losing_trades = Column(Integer, default=0)
    breakeven_trades = Column(Integer, default=0)

    win_rate = Column(Float, nullable=True)
    profit_factor = Column(Float, nullable=True)
    sharpe_ratio = Column(Float, nullable=True)
    sortino_ratio = Column(Float, nullable=True)
    calmar_ratio = Column(Float, nullable=True)
    max_drawdown_pct = Column(Float, nullable=True)
    max_drawdown_usd = Column(Float, nullable=True)

    total_pnl_pips = Column(Float, nullable=True)
    total_pnl_pct = Column(Float, nullable=True)
    avg_win_pips = Column(Float, nullable=True)
    avg_loss_pips = Column(Float, nullable=True)
    avg_rr_realized = Column(Float, nullable=True)
    expectancy_pips = Column(Float, nullable=True)
    expectancy_pct = Column(Float, nullable=True)

    # Spread/slippage used
    spread_pips = Column(Float, default=3.0)
    slippage_pips = Column(Float, default=1.0)
    commission_per_lot = Column(Float, default=0.0)

    # Monte Carlo
    monte_carlo_results = Column(JSON, nullable=True)

    status = Column(Enum(BacktestStatus), default=BacktestStatus.pending)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True), nullable=True)


class BacktestTrade(Base):
    __tablename__ = "backtest_trades"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    strategy_name = Column(String(100), nullable=False)

    direction = Column(String(10), nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit = Column(Float, nullable=False)
    exit_price = Column(Float, nullable=True)

    entry_time = Column(DateTime(timezone=True), nullable=False)
    exit_time = Column(DateTime(timezone=True), nullable=True)

    pnl_pips = Column(Float, nullable=True)
    pnl_pct = Column(Float, nullable=True)
    outcome = Column(String(20), nullable=True)  # win/loss/breakeven

    lots = Column(Float, default=1.0)
    spread_paid = Column(Float, default=0.0)
    slippage_paid = Column(Float, default=0.0)

    rr_ratio = Column(Float, nullable=True)
    confidence_score = Column(Float, nullable=True)

    # Indicators snapshot
    indicators = Column(JSON, nullable=True)

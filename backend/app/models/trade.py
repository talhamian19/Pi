from sqlalchemy import Column, String, Float, Boolean, DateTime, Integer, Enum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
import enum
from app.db.base import Base


class TradeStatus(str, enum.Enum):
    open = "open"
    closed = "closed"
    cancelled = "cancelled"


class Trade(Base):
    """Actual paper/live executed trades linked to signals."""
    __tablename__ = "trades"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    signal_id = Column(UUID(as_uuid=True), ForeignKey("signals.id"), nullable=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    symbol = Column(String(20), default="XAU/USD")
    direction = Column(String(10), nullable=False)
    lots = Column(Float, nullable=False)
    entry_price = Column(Float, nullable=False)
    stop_loss = Column(Float, nullable=False)
    take_profit = Column(Float, nullable=False)

    exit_price = Column(Float, nullable=True)
    pnl_usd = Column(Float, nullable=True)
    pnl_pips = Column(Float, nullable=True)
    pnl_pct = Column(Float, nullable=True)

    status = Column(Enum(TradeStatus), default=TradeStatus.open)
    is_paper = Column(Boolean, default=True)

    # Risk
    risk_amount_usd = Column(Float, nullable=True)
    account_balance_at_entry = Column(Float, nullable=True)

    opened_at = Column(DateTime(timezone=True), server_default=func.now())
    closed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

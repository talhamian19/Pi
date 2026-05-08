from sqlalchemy import Column, String, Boolean, DateTime, Float, Integer, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid
import enum
from app.db.base import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    trader = "trader"
    viewer = "viewer"


class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=True)  # nullable for OAuth
    full_name = Column(String, nullable=True)
    role = Column(Enum(UserRole), default=UserRole.trader)
    is_active = Column(Boolean, default=True)
    google_id = Column(String, unique=True, nullable=True)

    # Trading preferences
    risk_per_trade_pct = Column(Float, default=0.5)
    max_daily_loss_pct = Column(Float, default=3.0)
    preferred_sessions = Column(String, default="london,new_york")  # comma-separated
    paper_trading = Column(Boolean, default=True)

    # Notifications
    telegram_chat_id = Column(String, nullable=True)
    discord_webhook = Column(String, nullable=True)
    email_alerts = Column(Boolean, default=False)
    push_alerts = Column(Boolean, default=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)

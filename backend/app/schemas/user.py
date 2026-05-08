from pydantic import BaseModel, EmailStr, UUID4
from typing import Optional
from datetime import datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: Optional[str] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    risk_per_trade_pct: Optional[float] = None
    max_daily_loss_pct: Optional[float] = None
    preferred_sessions: Optional[str] = None
    paper_trading: Optional[bool] = None
    telegram_chat_id: Optional[str] = None
    email_alerts: Optional[bool] = None
    push_alerts: Optional[bool] = None


class UserResponse(BaseModel):
    id: UUID4
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool
    risk_per_trade_pct: float
    max_daily_loss_pct: float
    paper_trading: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LoginRequest(BaseModel):
    email: EmailStr
    password: str

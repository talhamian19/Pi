from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_
from typing import Optional, List
from datetime import datetime, timedelta
import uuid

from app.db.base import get_db
from app.models.signal import Signal, SignalStatus, SignalOutcome, SignalDirection
from app.schemas.signal import SignalResponse, SignalListResponse, SignalUpdate
from app.services.strategy.engine import strategy_engine
from app.services.market_data.manager import market_data_manager
from app.db.redis import cache_get, cache_set, cache_delete_pattern
from app.core.config import settings

router = APIRouter(prefix="/signals", tags=["signals"])


@router.get("/live", response_model=List[SignalResponse])
async def get_live_signals(
    timeframe: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Get currently active signals."""
    query = select(Signal).where(Signal.status == "active").order_by(desc(Signal.generated_at)).limit(20)
    if timeframe:
        query = query.where(Signal.timeframe == timeframe)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/generate")
async def generate_signal(
    timeframe: str = Query("H1"),
    background_tasks: BackgroundTasks = None,
    db: AsyncSession = Depends(get_db),
):
    """Run strategy engine now and return fresh signals."""
    cache_key = f"generated_signals:{timeframe}"
    cached = await cache_get(cache_key)
    if cached:
        return {"signals": cached, "cached": True}

    candle_data = {}
    for tf in ["M15", "H1", "H4"]:
        df = await market_data_manager.get_candles(timeframe=tf, count=500)
        if not df.empty:
            candle_data[tf] = df

    if not candle_data:
        raise HTTPException(status_code=503, detail="Market data unavailable")

    htf_data = {}
    h4_df = await market_data_manager.get_candles(timeframe="H4", count=200)
    if not h4_df.empty:
        htf_data["H4"] = h4_df

    signals = await strategy_engine.run_all(candle_data, htf_data)

    signal_dicts = []
    for sig in signals:
        s_dict = {
            "direction": sig.direction,
            "strategy_name": sig.strategy_name,
            "timeframe": sig.timeframe,
            "entry_price": sig.entry_price,
            "stop_loss": sig.stop_loss,
            "take_profit_1": sig.take_profit_1,
            "take_profit_2": sig.take_profit_2,
            "risk_reward_ratio": sig.risk_reward_ratio,
            "confidence_score": sig.raw_confidence,
            "ml_score": sig.ml_score,
            "reasoning": sig.reasoning,
            "conditions_met": sig.conditions_met,
            "session": sig.session,
            "market_regime": sig.market_regime,
            "htf_bias": sig.htf_bias,
            "rsi_value": sig.rsi,
            "adx_value": sig.adx,
            "atr_at_signal": sig.atr,
            "generated_at": sig.timestamp.isoformat(),
        }
        signal_dicts.append(s_dict)

        # Persist to DB
        if background_tasks:
            background_tasks.add_task(_save_signal_to_db, sig, db)

    await cache_set(cache_key, signal_dicts, ttl=settings.CACHE_SIGNAL_TTL)
    return {"signals": signal_dicts, "cached": False, "count": len(signal_dicts)}


@router.get("", response_model=SignalListResponse)
async def list_signals(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    direction: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    strategy: Optional[str] = Query(None),
    timeframe: Optional[str] = Query(None),
    outcome: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List signals with full filtering and pagination."""
    filters = []
    if direction:
        filters.append(Signal.direction == direction.upper())
    if status:
        filters.append(Signal.status == status)
    if strategy:
        filters.append(Signal.strategy_name == strategy)
    if timeframe:
        filters.append(Signal.timeframe == timeframe)
    if outcome:
        filters.append(Signal.outcome == outcome)
    if date_from:
        filters.append(Signal.generated_at >= date_from)
    if date_to:
        filters.append(Signal.generated_at <= date_to)

    count_query = select(func.count(Signal.id))
    if filters:
        count_query = count_query.where(and_(*filters))
    total = (await db.execute(count_query)).scalar()

    query = select(Signal).order_by(desc(Signal.generated_at))
    if filters:
        query = query.where(and_(*filters))
    query = query.offset((page - 1) * per_page).limit(per_page)

    result = await db.execute(query)
    signals = result.scalars().all()

    return SignalListResponse(
        signals=signals,
        total=total,
        page=page,
        per_page=per_page,
        pages=(total + per_page - 1) // per_page,
    )


@router.get("/{signal_id}", response_model=SignalResponse)
async def get_signal(signal_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Signal).where(Signal.id == signal_id))
    signal = result.scalar_one_or_none()
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")
    return signal


@router.patch("/{signal_id}", response_model=SignalResponse)
async def update_signal(
    signal_id: uuid.UUID,
    update: SignalUpdate,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Signal).where(Signal.id == signal_id))
    signal = result.scalar_one_or_none()
    if not signal:
        raise HTTPException(status_code=404, detail="Signal not found")

    for field, value in update.model_dump(exclude_unset=True).items():
        setattr(signal, field, value)

    await db.flush()
    await cache_delete_pattern("generated_signals:*")
    return signal


async def _save_signal_to_db(sig, db: AsyncSession):
    """Background task to persist signal."""
    try:
        signal = Signal(
            direction=sig.direction,
            timeframe=sig.timeframe,
            strategy_name=sig.strategy_name,
            entry_price=sig.entry_price,
            stop_loss=sig.stop_loss,
            take_profit_1=sig.take_profit_1,
            take_profit_2=sig.take_profit_2,
            risk_reward_ratio=sig.risk_reward_ratio,
            confidence_score=sig.raw_confidence,
            ml_score=sig.ml_score,
            reasoning=sig.reasoning,
            conditions_met=sig.conditions_met,
            session=sig.session,
            market_regime=sig.market_regime,
            htf_bias=sig.htf_bias,
            rsi_value=sig.rsi,
            adx_value=sig.adx,
            atr_at_signal=sig.atr,
            is_paper=True,
        )
        db.add(signal)
        await db.commit()
    except Exception as e:
        from loguru import logger
        logger.error(f"Failed to save signal to DB: {e}")

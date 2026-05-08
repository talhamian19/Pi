from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.base import get_db
from app.models.signal import Signal
from app.services.ml.scorer import ml_scorer

router = APIRouter(prefix="/ml", tags=["ml"])


@router.get("/model-info")
async def get_model_info():
    """Get current ML model info, training metadata, and feature importances."""
    return ml_scorer.get_model_info()


@router.post("/train")
async def trigger_training(
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Trigger ML model retraining on latest signal outcomes."""
    result = await db.execute(
        select(Signal).where(Signal.outcome.in_(["win", "loss"])).limit(5000)
    )
    signals = result.scalars().all()

    if len(signals) < ml_scorer.MIN_TRAINING_SAMPLES:
        raise HTTPException(
            status_code=400,
            detail=f"Need {ml_scorer.MIN_TRAINING_SAMPLES} labeled signals to train. "
                   f"Currently have {len(signals)}.",
        )

    records = [
        {
            "direction": s.direction,
            "strategy_name": s.strategy_name,
            "confidence_score": s.confidence_score,
            "risk_reward_ratio": s.risk_reward_ratio,
            "atr_at_signal": s.atr_at_signal,
            "rsi_value": s.rsi_value,
            "adx_value": s.adx_value,
            "macd_signal": s.macd_signal,
            "bb_position": s.bb_position,
            "ema_alignment": s.ema_alignment,
            "session": s.session,
            "market_regime": s.market_regime,
            "outcome": s.outcome,
        }
        for s in signals
    ]

    background_tasks.add_task(ml_scorer.train, records)
    return {"message": f"Training started with {len(records)} signals", "status": "running"}

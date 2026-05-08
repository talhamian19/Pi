"""
Celery background workers:
- Signal generation (every 15 min)
- Signal outcome tracking (every 5 min)
- ML retraining (weekly)
- Market regime detection (every 5 min)
"""
import asyncio
from celery import Celery
from loguru import logger
from app.core.config import settings

celery_app = Celery(
    "xauusd_trading",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "generate-signals-m15": {
            "task": "app.workers.tasks.generate_signals",
            "schedule": 900,  # every 15 minutes
        },
        "update-signal-outcomes": {
            "task": "app.workers.tasks.update_signal_outcomes",
            "schedule": 300,  # every 5 minutes
        },
        "broadcast-tick": {
            "task": "app.workers.tasks.broadcast_live_tick",
            "schedule": 5,  # every 5 seconds
        },
        "weekly-ml-retrain": {
            "task": "app.workers.tasks.retrain_ml_model",
            "schedule": 604800,  # weekly
        },
    },
)


def run_async(coro):
    """Run an async coroutine from Celery sync context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.workers.tasks.generate_signals")
def generate_signals():
    async def _run():
        from app.services.market_data.manager import market_data_manager
        from app.services.strategy.engine import strategy_engine
        from app.services.ml.scorer import ml_scorer
        from app.api.websocket import broadcast_new_signal
        from app.db.base import AsyncSessionLocal
        from app.models.signal import Signal

        candle_data = {}
        for tf in ["M15", "H1", "H4"]:
            df = await market_data_manager.get_candles(timeframe=tf, count=500)
            if not df.empty:
                candle_data[tf] = df

        if not candle_data:
            return

        htf_data = {}
        h4 = await market_data_manager.get_candles(timeframe="H4", count=200)
        if not h4.empty:
            htf_data["H4"] = h4

        strategy_engine.inject_ml_scorer(ml_scorer)
        signals = await strategy_engine.run_all(candle_data, htf_data)

        async with AsyncSessionLocal() as db:
            for sig in signals:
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
                await broadcast_new_signal({
                    "direction": sig.direction,
                    "strategy": sig.strategy_name,
                    "entry": sig.entry_price,
                    "sl": sig.stop_loss,
                    "tp": sig.take_profit_1,
                    "rr": sig.risk_reward_ratio,
                    "confidence": sig.raw_confidence,
                })
            await db.commit()
            logger.info(f"Worker: Generated {len(signals)} signals")

    run_async(_run())


@celery_app.task(name="app.workers.tasks.update_signal_outcomes")
def update_signal_outcomes():
    """Check active signals against current price to update TP/SL hits."""
    async def _run():
        from app.services.market_data.manager import market_data_manager
        from app.db.base import AsyncSessionLocal
        from app.models.signal import Signal, SignalStatus, SignalOutcome
        from sqlalchemy import select
        from datetime import datetime, timedelta

        tick = await market_data_manager.get_latest_tick()
        if not tick:
            return

        current_price = tick.mid
        now = datetime.utcnow()

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Signal).where(Signal.status == "active")
            )
            active_signals = result.scalars().all()

            for sig in active_signals:
                # Expiry check (4 hours for intraday signals)
                age = (now - sig.generated_at).total_seconds() / 3600
                if age > 4:
                    sig.status = SignalStatus.expired.value
                    sig.outcome = SignalOutcome.pending.value
                    continue

                # TP/SL checks
                if sig.direction == "BUY":
                    if current_price <= sig.stop_loss:
                        sig.status = SignalStatus.hit_sl.value
                        sig.outcome = SignalOutcome.loss.value
                        sig.exit_price = sig.stop_loss
                        sig.exit_time = now
                        sig.pnl_pips = round(sig.stop_loss - sig.entry_price, 2)
                    elif current_price >= sig.take_profit_1:
                        sig.status = SignalStatus.hit_tp.value
                        sig.outcome = SignalOutcome.win.value
                        sig.exit_price = sig.take_profit_1
                        sig.exit_time = now
                        sig.pnl_pips = round(sig.take_profit_1 - sig.entry_price, 2)
                elif sig.direction == "SELL":
                    if current_price >= sig.stop_loss:
                        sig.status = SignalStatus.hit_sl.value
                        sig.outcome = SignalOutcome.loss.value
                        sig.exit_price = sig.stop_loss
                        sig.exit_time = now
                        sig.pnl_pips = round(sig.entry_price - sig.stop_loss, 2)
                    elif current_price <= sig.take_profit_1:
                        sig.status = SignalStatus.hit_tp.value
                        sig.outcome = SignalOutcome.win.value
                        sig.exit_price = sig.take_profit_1
                        sig.exit_time = now
                        sig.pnl_pips = round(sig.entry_price - sig.take_profit_1, 2)

            await db.commit()

    run_async(_run())


@celery_app.task(name="app.workers.tasks.broadcast_live_tick")
def broadcast_live_tick():
    async def _run():
        from app.api.websocket import broadcast_tick
        await broadcast_tick()
    run_async(_run())


@celery_app.task(name="app.workers.tasks.retrain_ml_model")
def retrain_ml_model():
    async def _run():
        from app.db.base import AsyncSessionLocal
        from app.models.signal import Signal
        from app.services.ml.scorer import ml_scorer
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Signal).where(Signal.outcome.in_(["win", "loss"])).limit(5000)
            )
            signals = result.scalars().all()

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

        result = ml_scorer.train(records)
        logger.info(f"Weekly ML retrain: {result}")

    run_async(_run())

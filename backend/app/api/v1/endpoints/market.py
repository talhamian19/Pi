from fastapi import APIRouter, Query, HTTPException
from typing import Optional
from datetime import datetime

from app.services.market_data.manager import market_data_manager
from app.db.redis import cache_get, cache_set

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/candles")
async def get_candles(
    timeframe: str = Query("H1"),
    count: int = Query(500, ge=10, le=5000),
):
    """Get OHLCV candle data."""
    df = await market_data_manager.get_candles(timeframe=timeframe, count=count)
    if df.empty:
        raise HTTPException(status_code=503, detail="Market data unavailable")

    records = df.reset_index().to_dict("records")
    return {
        "symbol": "XAU/USD",
        "timeframe": timeframe,
        "count": len(records),
        "candles": records,
    }


@router.get("/tick")
async def get_tick():
    """Get latest XAU/USD tick (bid/ask/spread)."""
    tick = await market_data_manager.get_latest_tick()
    if not tick:
        raise HTTPException(status_code=503, detail="Tick data unavailable")
    return {
        "symbol": tick.symbol,
        "bid": tick.bid,
        "ask": tick.ask,
        "mid": tick.mid,
        "spread": round(tick.spread, 4),
        "timestamp": tick.timestamp.isoformat(),
    }


@router.get("/provider")
async def get_provider_info():
    """Returns which data provider is active."""
    provider = market_data_manager._active_provider
    return {
        "active_provider": provider.name if provider else "synthetic_demo",
        "available_providers": [p.name for p in market_data_manager.providers],
        "note": "Synthetic demo data is used when no API keys are configured",
    }

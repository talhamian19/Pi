from fastapi import APIRouter
from app.api.v1.endpoints import signals, analytics, backtests, auth, market, ml

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth.router)
api_router.include_router(signals.router)
api_router.include_router(analytics.router)
api_router.include_router(backtests.router)
api_router.include_router(market.router)
api_router.include_router(ml.router)

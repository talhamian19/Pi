from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
from loguru import logger
import asyncio

from app.core.config import settings
from app.core.logging import setup_logging
from app.api.v1.router import api_router
from app.api.websocket import websocket_endpoint
from app.db.base import engine, Base
from app.services.market_data.manager import market_data_manager
from app.services.strategy.engine import strategy_engine
from app.services.ml.scorer import ml_scorer


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    setup_logging()
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")

    # Initialize DB tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables initialized")

    # Initialize market data
    await market_data_manager.initialize()

    # Wire ML scorer into strategy engine
    strategy_engine.inject_ml_scorer(ml_scorer)
    logger.info(f"ML scorer loaded. Trained: {ml_scorer.is_trained}")

    logger.info("Platform ready")
    yield

    # Shutdown
    logger.info("Shutting down...")
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Professional AI-powered XAUUSD trading signal platform",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(api_router)


@app.websocket("/ws")
async def websocket_route(websocket: WebSocket):
    await websocket_endpoint(websocket)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "market_data_provider": (
            market_data_manager._active_provider.name
            if market_data_manager._active_provider
            else "synthetic_demo"
        ),
        "ml_model_trained": ml_scorer.is_trained,
    }

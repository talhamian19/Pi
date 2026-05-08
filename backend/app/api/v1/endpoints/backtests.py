from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
import uuid
from datetime import datetime

from app.db.base import get_db
from app.models.backtest import BacktestRun
from app.schemas.backtest import BacktestRequest, BacktestResponse
from app.services.backtesting.engine import BacktestEngine
from app.services.market_data.manager import market_data_manager

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.post("/run", response_model=BacktestResponse)
async def run_backtest(
    request: BacktestRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Submit a backtest run. Runs async in background."""
    run = BacktestRun(
        strategy_name=request.strategy_name,
        timeframe=request.timeframe,
        start_date=request.start_date,
        end_date=request.end_date,
        spread_pips=request.spread_pips,
        slippage_pips=request.slippage_pips,
        commission_per_lot=request.commission_per_lot,
        is_walk_forward=request.walk_forward,
        config=request.model_dump(),
        status="pending",
    )
    db.add(run)
    await db.flush()
    run_id = str(run.id)

    background_tasks.add_task(
        _execute_backtest,
        run_id=run_id,
        request=request,
    )

    return BacktestResponse(
        id=run_id,
        strategy_name=run.strategy_name,
        timeframe=run.timeframe,
        start_date=run.start_date,
        end_date=run.end_date,
        total_trades=0, winning_trades=0, losing_trades=0, breakeven_trades=0,
        win_rate=0, profit_factor=0, max_drawdown_pct=0, max_drawdown_usd=0,
        total_pnl_pips=0, total_pnl_pct=0, avg_win_pips=0, avg_loss_pips=0,
        avg_rr_realized=0, expectancy_pips=0,
        spread_pips=run.spread_pips, slippage_pips=run.slippage_pips,
        monte_carlo=None, status="pending",
        created_at=run.created_at or datetime.utcnow(),
    )


@router.get("/{run_id}")
async def get_backtest(run_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(BacktestRun).where(BacktestRun.id == run_id))
    run = result.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=404, detail="Backtest run not found")
    return run


@router.get("")
async def list_backtests(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(BacktestRun).order_by(BacktestRun.created_at.desc()).limit(50))
    return result.scalars().all()


async def _execute_backtest(run_id: str, request: BacktestRequest):
    """Background task: run backtest and store results."""
    from app.db.base import AsyncSessionLocal
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(select(BacktestRun).where(BacktestRun.id == uuid.UUID(run_id)))
            run = result.scalar_one_or_none()
            if not run:
                return

            run.status = "running"
            await db.flush()

            df = await market_data_manager.get_candles(
                timeframe=request.timeframe,
                count=5000,
                use_cache=False,
            )

            engine = BacktestEngine(
                strategy_name=request.strategy_name,
                initial_balance=request.initial_balance,
                risk_per_trade_pct=request.risk_per_trade_pct,
                spread_pips=request.spread_pips,
                slippage_pips=request.slippage_pips,
            )

            if request.walk_forward:
                results = engine.run_walk_forward(df, n_windows=request.walk_forward_windows)
            else:
                results = engine.run(df, start_date=request.start_date, end_date=request.end_date)

            if "error" in results:
                run.status = "failed"
                run.error_message = results["error"]
            else:
                mc_results = None
                if request.monte_carlo_runs > 0:
                    mc_results = engine.run_monte_carlo(results, n_simulations=request.monte_carlo_runs)

                run.total_trades = results.get("total_trades", 0)
                run.winning_trades = results.get("winning_trades", 0)
                run.losing_trades = results.get("losing_trades", 0)
                run.win_rate = results.get("win_rate", 0)
                run.profit_factor = results.get("profit_factor", 0)
                run.sharpe_ratio = results.get("sharpe_ratio")
                run.max_drawdown_pct = results.get("max_drawdown_pct", 0)
                run.max_drawdown_usd = results.get("max_drawdown_usd", 0)
                run.total_pnl_pips = results.get("total_pnl_pips", 0)
                run.total_pnl_pct = results.get("total_pnl_pct", 0)
                run.avg_win_pips = results.get("avg_win_pips", 0)
                run.avg_loss_pips = results.get("avg_loss_pips", 0)
                run.avg_rr_realized = results.get("avg_rr_realized", 0)
                run.expectancy_pips = results.get("expectancy_pips", 0)
                run.monte_carlo_results = mc_results
                run.status = "completed"
                run.completed_at = datetime.utcnow()

            await db.commit()

        except Exception as e:
            from loguru import logger
            logger.error(f"Backtest execution failed: {e}", exc_info=True)
            try:
                run.status = "failed"
                run.error_message = str(e)
                await db.commit()
            except Exception:
                pass

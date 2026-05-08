from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from typing import Optional
from datetime import datetime, timedelta
import numpy as np

from app.db.base import get_db
from app.models.signal import Signal
from app.schemas.analytics import AnalyticsSummary, MarketConditions, StrategyStats, EquityCurvePoint, SessionStats
from app.services.market_data.manager import market_data_manager
from app.services.strategy.engine import strategy_engine
from app.db.redis import cache_get, cache_set
from app.core.config import settings

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
async def get_analytics_summary(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
):
    """Comprehensive analytics summary for the dashboard."""
    cache_key = f"analytics:summary:{days}"
    cached = await cache_get(cache_key)
    if cached:
        return cached

    since = datetime.utcnow() - timedelta(days=days)
    result = await db.execute(
        select(Signal).where(Signal.generated_at >= since)
    )
    signals = result.scalars().all()

    closed = [s for s in signals if s.outcome in ["win", "loss", "breakeven"]]
    wins = [s for s in closed if s.outcome == "win"]
    losses = [s for s in closed if s.outcome == "loss"]

    total = len(signals)
    active = sum(1 for s in signals if s.status == "active")
    win_rate = len(wins) / len(closed) if closed else 0

    win_pips = [s.pnl_pips for s in wins if s.pnl_pips]
    loss_pips = [abs(s.pnl_pips) for s in losses if s.pnl_pips]

    avg_win = float(np.mean(win_pips)) if win_pips else 0
    avg_loss = float(np.mean(loss_pips)) if loss_pips else 0
    gross_profit = sum(win_pips) if win_pips else 0
    gross_loss = sum(loss_pips) if loss_pips else 0
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else 0
    expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)
    total_pips = sum(s.pnl_pips for s in closed if s.pnl_pips)

    # Sharpe
    pnl_pcts = [s.pnl_pct for s in closed if s.pnl_pct]
    sharpe = None
    sortino = None
    if len(pnl_pcts) > 5:
        arr = np.array(pnl_pcts)
        if np.std(arr) > 0:
            sharpe = round(float(np.mean(arr) / np.std(arr) * np.sqrt(252)), 3)
        neg = arr[arr < 0]
        if len(neg) > 0 and np.std(neg) > 0:
            sortino = round(float(np.mean(arr) / np.std(neg) * np.sqrt(252)), 3)

    # Max drawdown
    running = 0
    peak = 0
    max_dd_pips = 0
    max_dd_pct = 0
    for s in sorted(closed, key=lambda x: x.generated_at):
        running += s.pnl_pips or 0
        peak = max(peak, running)
        dd = peak - running
        if dd > max_dd_pips:
            max_dd_pips = dd
            max_dd_pct = (dd / abs(peak)) * 100 if peak != 0 else 0

    # Strategy breakdown
    strategy_map = {}
    for s in closed:
        sn = s.strategy_name
        if sn not in strategy_map:
            strategy_map[sn] = {"wins": 0, "losses": 0, "pips": [], "rr": [], "conf": []}
        if s.outcome == "win":
            strategy_map[sn]["wins"] += 1
        else:
            strategy_map[sn]["losses"] += 1
        if s.pnl_pips:
            strategy_map[sn]["pips"].append(s.pnl_pips)
        if s.risk_reward_ratio:
            strategy_map[sn]["rr"].append(s.risk_reward_ratio)
        if s.confidence_score:
            strategy_map[sn]["conf"].append(s.confidence_score)

    strategy_breakdown = []
    for sn, data in strategy_map.items():
        total_s = data["wins"] + data["losses"]
        wr = data["wins"] / total_s if total_s else 0
        gp = sum(p for p in data["pips"] if p > 0)
        gl = abs(sum(p for p in data["pips"] if p < 0))
        pf = gp / gl if gl > 0 else 0
        exp = float(np.mean(data["pips"])) if data["pips"] else 0
        avg_rr = float(np.mean(data["rr"])) if data["rr"] else 0

        # Per-strategy Sharpe
        strat_sharpe = None
        if data["pips"] and len(data["pips"]) > 5:
            arr = np.array(data["pips"])
            if np.std(arr) > 0:
                strat_sharpe = round(float(np.mean(arr) / np.std(arr) * np.sqrt(252)), 3)

        strategy_breakdown.append(StrategyStats(
            strategy_name=sn,
            total_signals=total_s,
            wins=data["wins"],
            losses=data["losses"],
            win_rate=round(wr, 4),
            avg_confidence=round(float(np.mean(data["conf"])), 1) if data["conf"] else 0,
            total_pips=round(sum(data["pips"]), 2) if data["pips"] else 0,
            expectancy=round(exp, 2),
            profit_factor=round(pf, 3),
            sharpe=strat_sharpe,
            avg_rr=round(avg_rr, 2),
        ))

    # Session breakdown
    session_map = {}
    for s in closed:
        sess = s.session or "unknown"
        if sess not in session_map:
            session_map[sess] = {"wins": 0, "losses": 0, "pips": [], "strategies": {}}
        if s.outcome == "win":
            session_map[sess]["wins"] += 1
        else:
            session_map[sess]["losses"] += 1
        if s.pnl_pips:
            session_map[sess]["pips"].append(s.pnl_pips)
        sn = s.strategy_name
        session_map[sess]["strategies"][sn] = session_map[sess]["strategies"].get(sn, 0) + 1

    session_breakdown = []
    for sess, data in session_map.items():
        total_s = data["wins"] + data["losses"]
        wr = data["wins"] / total_s if total_s else 0
        avg_p = float(np.mean(data["pips"])) if data["pips"] else 0
        best_strat = max(data["strategies"], key=data["strategies"].get) if data["strategies"] else "N/A"
        session_breakdown.append(SessionStats(
            session=sess,
            signals=total_s,
            win_rate=round(wr, 4),
            avg_pips=round(avg_p, 2),
            best_strategy=best_strat,
        ))

    # Equity curve
    equity_curve = []
    running_pct = 0
    peak_pct = 0
    for s in sorted(closed, key=lambda x: x.generated_at):
        running_pct += s.pnl_pct or 0
        peak_pct = max(peak_pct, running_pct)
        dd = peak_pct - running_pct
        equity_curve.append(EquityCurvePoint(
            timestamp=s.generated_at,
            equity=round(10000 * (1 + running_pct / 100), 2),
            drawdown=round(dd, 4),
            cumulative_pips=round(sum(
                (ss.pnl_pips or 0) for ss in closed
                if ss.generated_at <= s.generated_at
            ), 2),
        ))

    # Consecutive tracking
    sorted_closed = sorted(closed, key=lambda x: x.generated_at, reverse=True)
    consecutive_wins = 0
    consecutive_losses = 0
    for s in sorted_closed:
        if s.outcome == "win":
            if consecutive_losses > 0:
                break
            consecutive_wins += 1
        elif s.outcome == "loss":
            if consecutive_wins > 0:
                break
            consecutive_losses += 1
        else:
            break

    summary = AnalyticsSummary(
        total_signals=total,
        active_signals=active,
        total_trades=len(closed),
        paper_trades=sum(1 for s in closed if s.is_paper),
        live_trades=sum(1 for s in closed if not s.is_paper),
        win_rate=round(win_rate, 4),
        profit_factor=round(profit_factor, 3),
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        expectancy_pips=round(expectancy, 2),
        expectancy_pct=round(expectancy / 100, 4),
        total_pips=round(total_pips, 2),
        total_pct=round(sum(pnl_pcts), 4),
        avg_win_pips=round(avg_win, 2),
        avg_loss_pips=round(avg_loss, 2),
        best_trade_pips=round(max(win_pips, default=0), 2),
        worst_trade_pips=round(-max(loss_pips, default=0), 2),
        avg_rr_realized=round(avg_win / avg_loss, 3) if avg_loss > 0 else 0,
        max_drawdown_pct=round(max_dd_pct, 3),
        max_drawdown_pips=round(max_dd_pips, 2),
        current_drawdown_pct=round((peak - running) / abs(peak) * 100 if peak != 0 else 0, 3),
        consecutive_losses=consecutive_losses,
        consecutive_wins=consecutive_wins,
        strategy_breakdown=strategy_breakdown,
        session_breakdown=session_breakdown,
        equity_curve=equity_curve,
        drawdown_periods=[],
        period_start=since,
        period_end=datetime.utcnow(),
        last_updated=datetime.utcnow(),
    )

    await cache_set(cache_key, summary.model_dump(), ttl=settings.CACHE_ANALYTICS_TTL)
    return summary


@router.get("/market-conditions", response_model=MarketConditions)
async def get_market_conditions():
    """Current market conditions snapshot."""
    cache_key = "market:conditions"
    cached = await cache_get(cache_key)
    if cached:
        return cached

    df = await market_data_manager.get_candles(timeframe="H1", count=100)
    tick = await market_data_manager.get_latest_tick()

    if df.empty:
        return MarketConditions(
            regime="unknown", trend_direction="unknown", volatility_level="unknown",
            session="unknown", atr=0, rsi=50, adx=0, spread=3.0,
            is_news_window=False, next_event=None, dxy_trend=None,
            timestamp=datetime.utcnow(),
        )

    regime_info = strategy_engine.get_market_regime_summary(df)
    spread = tick.spread if tick else settings.SPREAD_PIPS / 100

    conditions = {
        **regime_info,
        "trend_direction": regime_info.get("ema_trend", "neutral"),
        "volatility_level": "high" if regime_info.get("atr", 0) > 5 else "normal",
        "spread": round(spread, 4),
        "is_news_window": False,
        "next_event": None,
        "dxy_trend": None,
        "timestamp": datetime.utcnow().isoformat(),
    }

    await cache_set(cache_key, conditions, ttl=30)
    return conditions

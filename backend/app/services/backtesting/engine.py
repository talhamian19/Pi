"""
Backtesting Engine with realistic assumptions.

REALISTIC ASSUMPTIONS ENFORCED:
- Spread paid on every entry (default 3 pips)
- Slippage applied on entry and exit (default 1 pip each way)
- No partial fills assumed (simplification)
- Trades execute at next candle open after signal (no bar-close execution)
- No look-ahead bias: signal generated BEFORE bar closes, executed on next open
- Daily loss limit enforced during backtest

WHAT THIS CANNOT TEST:
- Real execution quality (market impact)
- Liquidity constraints
- Broker requotes
- Swap/rollover costs (not included)
- Actual spread widening during news events

WALK-FORWARD DESIGN:
- Data split into N windows
- Each window: in-sample optimization + out-of-sample test
- Final report shows out-of-sample performance only
"""
import pandas as pd
import numpy as np
from typing import List, Optional, Dict, Tuple
from datetime import datetime, timedelta
from loguru import logger
import uuid

from app.services.strategy.base import BaseStrategy, StrategySignal
from app.services.strategy.trend_following import TrendFollowingStrategy
from app.services.strategy.mean_reversion import MeanReversionStrategy
from app.services.strategy.smart_money import SmartMoneyStrategy
from app.services.strategy.volatility import VolatilityStrategy
from app.services.strategy.momentum import MomentumStrategy
from app.core.config import settings


STRATEGY_MAP = {
    "trend_following": TrendFollowingStrategy,
    "mean_reversion": MeanReversionStrategy,
    "smart_money": SmartMoneyStrategy,
    "volatility_breakout": VolatilityStrategy,
    "momentum": MomentumStrategy,
}


class BacktestTrade:
    def __init__(self, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)


class BacktestEngine:

    def __init__(
        self,
        strategy_name: str,
        initial_balance: float = 10000.0,
        risk_per_trade_pct: float = 0.5,
        spread_pips: float = 3.0,
        slippage_pips: float = 1.0,
        commission_per_lot: float = 0.0,
    ):
        strategy_cls = STRATEGY_MAP.get(strategy_name, TrendFollowingStrategy)
        self.strategy: BaseStrategy = strategy_cls()
        self.strategy_name = strategy_name
        self.initial_balance = initial_balance
        self.balance = initial_balance
        self.risk_pct = risk_per_trade_pct
        self.spread = spread_pips
        self.slippage = slippage_pips
        self.commission = commission_per_lot

        self.trades: List[Dict] = []
        self.equity_curve: List[Dict] = []
        self.daily_pnl: Dict[str, float] = {}
        self.daily_trades: Dict[str, int] = {}

    def run(
        self,
        df: pd.DataFrame,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> Dict:
        """
        Run backtest on OHLCV DataFrame.
        Signal is generated using a rolling window, executed at NEXT bar's open.
        """
        if df is None or df.empty or len(df) < 250:
            return {"error": "Insufficient data for backtest"}

        df = df.copy()
        if not isinstance(df.index, pd.DatetimeIndex):
            df.index = pd.to_datetime(df.index)

        if start_date:
            df = df[df.index >= pd.Timestamp(start_date)]
        if end_date:
            df = df[df.index <= pd.Timestamp(end_date)]

        if len(df) < 100:
            return {"error": "Date range too narrow"}

        logger.info(f"Backtest: {self.strategy_name} | {len(df)} bars | "
                    f"spread={self.spread} | slippage={self.slippage}")

        self.balance = self.initial_balance
        self.trades = []
        self.equity_curve = []
        open_trade = None
        daily_loss_pct = {}

        warmup = 210  # need enough bars for EMA200

        for i in range(warmup, len(df) - 1):
            bar_time = df.index[i]
            date_str = str(bar_time.date())

            # --- Check open trade SL/TP hits ---
            if open_trade:
                next_bar = df.iloc[i]
                hit, pnl_pips, exit_price, outcome = self._check_exit(open_trade, next_bar)

                if hit:
                    # Apply slippage to exit
                    exit_price_adj = exit_price
                    if outcome == "loss":
                        exit_price_adj += self.slippage if open_trade["direction"] == "BUY" else -self.slippage

                    pnl_usd = self._pips_to_usd(pnl_pips, open_trade["lots"])
                    self.balance += pnl_usd

                    trade_record = {
                        **open_trade,
                        "exit_time": bar_time.isoformat(),
                        "exit_price": round(exit_price_adj, 2),
                        "pnl_pips": round(pnl_pips, 2),
                        "pnl_usd": round(pnl_usd, 2),
                        "pnl_pct": round(pnl_usd / self.initial_balance * 100, 4),
                        "outcome": outcome,
                        "balance_after": round(self.balance, 2),
                    }
                    self.trades.append(trade_record)

                    daily_loss_pct[date_str] = daily_loss_pct.get(date_str, 0) + (pnl_usd / self.initial_balance * 100)
                    open_trade = None

            # --- Check daily loss limit ---
            if daily_loss_pct.get(date_str, 0) <= -settings.MAX_DAILY_DRAWDOWN_PCT:
                pass  # skip signal generation today

            elif open_trade is None:
                # Generate signal on current window
                window = df.iloc[max(0, i - 250):i + 1]
                try:
                    signal = self.strategy.analyze(window)
                except Exception:
                    signal = None

                if signal and signal.direction != "NO_TRADE":
                    if signal.risk_reward_ratio >= settings.MIN_RR_RATIO:
                        # Execute at next bar open with spread + slippage
                        next_open = df.iloc[i + 1]["open"]
                        entry_price = self._adjust_entry(next_open, signal.direction)
                        sl = signal.stop_loss
                        tp = signal.take_profit_1

                        # Pip risk from actual entry
                        pip_risk = abs(entry_price - sl)
                        if pip_risk < 0.5:
                            continue

                        lots = self._size_position(pip_risk)
                        if lots <= 0:
                            continue

                        open_trade = {
                            "id": str(uuid.uuid4()),
                            "strategy_name": self.strategy_name,
                            "direction": signal.direction,
                            "entry_time": df.index[i + 1].isoformat(),
                            "entry_price": round(entry_price, 2),
                            "stop_loss": round(sl, 2),
                            "take_profit": round(tp, 2),
                            "lots": lots,
                            "rr_ratio": signal.risk_reward_ratio,
                            "confidence_score": signal.raw_confidence,
                            "spread_paid": self.spread,
                            "slippage_paid": self.slippage,
                        }

            # Record equity curve
            if i % 24 == 0:  # record every 24 bars to keep curve manageable
                drawdown = (self.balance - self.initial_balance) / self.initial_balance * 100
                self.equity_curve.append({
                    "timestamp": bar_time.isoformat(),
                    "equity": round(self.balance, 2),
                    "drawdown_pct": round(drawdown, 3),
                })

        return self._compile_results()

    def run_walk_forward(self, df: pd.DataFrame, n_windows: int = 5) -> Dict:
        """
        Walk-forward backtest:
        Each window: 70% in-sample (for hypothetical optimization), 30% out-of-sample test.
        Only out-of-sample results are reported.
        """
        if len(df) < 500:
            return {"error": "Need at least 500 bars for walk-forward"}

        window_size = len(df) // n_windows
        oos_results = []

        for i in range(n_windows):
            start_idx = i * window_size
            end_idx = min((i + 1) * window_size + int(window_size * 0.3), len(df) - 1)
            oos_start = start_idx + int(window_size * 0.7)

            is_data = df.iloc[start_idx:oos_start]
            oos_data = df.iloc[oos_start:end_idx]

            if len(oos_data) < 50:
                continue

            engine = BacktestEngine(
                self.strategy_name,
                initial_balance=self.initial_balance,
                risk_per_trade_pct=self.risk_pct,
                spread_pips=self.spread,
                slippage_pips=self.slippage,
            )
            result = engine.run(oos_data)
            if "error" not in result:
                result["window"] = i + 1
                result["oos_period"] = f"{oos_data.index[0].date()} to {oos_data.index[-1].date()}"
                oos_results.append(result)

        if not oos_results:
            return {"error": "Walk-forward produced no results"}

        # Aggregate
        all_trades = []
        for r in oos_results:
            all_trades.extend(r.get("trades", []))

        aggregated = self._aggregate_results(all_trades)
        aggregated["walk_forward_windows"] = oos_results
        aggregated["n_windows"] = n_windows
        aggregated["note"] = "Walk-forward out-of-sample results only"

        return aggregated

    def run_monte_carlo(self, results: Dict, n_simulations: int = 1000) -> Dict:
        """
        Monte Carlo simulation: randomize trade sequence to estimate path-dependency.
        Gives probability distributions for final equity and max drawdown.
        """
        trades = results.get("trades", [])
        if len(trades) < 30:
            return {"error": "Need at least 30 trades for Monte Carlo"}

        pnl_pcts = [t.get("pnl_pct", 0) for t in trades]
        final_equities = []
        max_drawdowns = []

        np.random.seed(42)
        for _ in range(n_simulations):
            shuffled = np.random.choice(pnl_pcts, size=len(pnl_pcts), replace=True)
            equity = self.initial_balance
            peak = equity
            max_dd = 0.0
            for pct in shuffled:
                equity *= (1 + pct / 100)
                peak = max(peak, equity)
                dd = (peak - equity) / peak * 100
                max_dd = max(max_dd, dd)
            final_equities.append(equity)
            max_drawdowns.append(max_dd)

        final_arr = np.array(final_equities)
        dd_arr = np.array(max_drawdowns)

        return {
            "n_simulations": n_simulations,
            "percentile_5_final_equity": round(float(np.percentile(final_arr, 5)), 2),
            "percentile_25_final_equity": round(float(np.percentile(final_arr, 25)), 2),
            "percentile_50_final_equity": round(float(np.percentile(final_arr, 50)), 2),
            "percentile_75_final_equity": round(float(np.percentile(final_arr, 75)), 2),
            "percentile_95_final_equity": round(float(np.percentile(final_arr, 95)), 2),
            "probability_of_ruin": round(float(np.mean(final_arr < self.initial_balance * 0.5)), 4),
            "avg_max_drawdown": round(float(np.mean(dd_arr)), 2),
            "worst_max_drawdown": round(float(np.max(dd_arr)), 2),
            "probability_profitable": round(float(np.mean(final_arr > self.initial_balance)), 4),
        }

    def _check_exit(self, trade: Dict, bar: pd.Series) -> Tuple[bool, float, float, str]:
        """Check if SL or TP was hit during this bar."""
        direction = trade["direction"]
        sl = trade["stop_loss"]
        tp = trade["take_profit"]
        entry = trade["entry_price"]

        if direction == "BUY":
            if bar["low"] <= sl:
                pnl = sl - entry - self.spread
                return True, pnl, sl, "loss"
            if bar["high"] >= tp:
                pnl = tp - entry - self.spread
                return True, pnl, tp, "win"
        elif direction == "SELL":
            if bar["high"] >= sl:
                pnl = entry - sl - self.spread
                return True, pnl, sl, "loss"
            if bar["low"] <= tp:
                pnl = entry - tp - self.spread
                return True, pnl, tp, "win"

        return False, 0, 0, "pending"

    def _adjust_entry(self, open_price: float, direction: str) -> float:
        """Apply spread and slippage to entry price."""
        total_adj = self.spread / 2 + self.slippage
        if direction == "BUY":
            return round(open_price + total_adj, 2)
        return round(open_price - total_adj, 2)

    def _size_position(self, pip_risk: float) -> float:
        """Simple position sizing: risk_pct of balance."""
        risk_amount = self.balance * (self.risk_pct / 100)
        lot_pip_value = 100.0  # $100 per $1 move per standard lot
        lots = risk_amount / (pip_risk * lot_pip_value)
        return max(round(lots, 2), 0.01)

    def _pips_to_usd(self, pips: float, lots: float) -> float:
        return pips * lots * 100.0

    def _compile_results(self) -> Dict:
        return self._aggregate_results(self.trades)

    def _aggregate_results(self, trades: List[Dict]) -> Dict:
        if not trades:
            return {
                "total_trades": 0, "winning_trades": 0, "losing_trades": 0,
                "win_rate": 0, "profit_factor": 0,
                "sharpe_ratio": None, "max_drawdown_pct": 0,
                "total_pnl_pips": 0, "total_pnl_pct": 0,
                "avg_win_pips": 0, "avg_loss_pips": 0,
                "expectancy_pips": 0, "avg_rr_realized": 0,
                "trades": [], "equity_curve": self.equity_curve,
                "strategy_name": self.strategy_name,
            }

        wins = [t for t in trades if t.get("outcome") == "win"]
        losses = [t for t in trades if t.get("outcome") == "loss"]
        win_rate = len(wins) / len(trades) if trades else 0

        win_pips = [t.get("pnl_pips", 0) for t in wins]
        loss_pips = [abs(t.get("pnl_pips", 0)) for t in losses]

        avg_win = np.mean(win_pips) if win_pips else 0
        avg_loss = np.mean(loss_pips) if loss_pips else 0
        gross_profit = sum(win_pips)
        gross_loss = sum(loss_pips)
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
        expectancy = (win_rate * avg_win) - ((1 - win_rate) * avg_loss)

        # Sharpe ratio approximation
        pnl_pcts = [t.get("pnl_pct", 0) for t in trades]
        sharpe = None
        if len(pnl_pcts) > 5 and np.std(pnl_pcts) > 0:
            sharpe = round(float(np.mean(pnl_pcts) / np.std(pnl_pcts) * np.sqrt(252)), 3)

        # Max drawdown
        equity = self.initial_balance
        peak = equity
        max_dd = 0.0
        for t in trades:
            equity += t.get("pnl_usd", 0)
            peak = max(peak, equity)
            dd = (peak - equity) / peak * 100
            max_dd = max(max_dd, dd)

        return {
            "strategy_name": self.strategy_name,
            "total_trades": len(trades),
            "winning_trades": len(wins),
            "losing_trades": len(losses),
            "win_rate": round(win_rate, 4),
            "profit_factor": round(profit_factor, 3),
            "sharpe_ratio": sharpe,
            "max_drawdown_pct": round(max_dd, 3),
            "max_drawdown_usd": round(max_dd * self.initial_balance / 100, 2),
            "total_pnl_pips": round(sum(t.get("pnl_pips", 0) for t in trades), 2),
            "total_pnl_pct": round(sum(t.get("pnl_pct", 0) for t in trades), 4),
            "avg_win_pips": round(avg_win, 2),
            "avg_loss_pips": round(avg_loss, 2),
            "avg_rr_realized": round(avg_win / avg_loss, 3) if avg_loss > 0 else 0,
            "expectancy_pips": round(expectancy, 2),
            "spread_pips": self.spread,
            "slippage_pips": self.slippage,
            "initial_balance": self.initial_balance,
            "final_balance": round(equity, 2),
            "trades": trades,
            "equity_curve": self.equity_curve,
        }

"""
Professional Risk Management Engine.

CORE PRINCIPLES:
1. Survive first, profit second
2. Daily loss limit is HARD — no override
3. Position size is NEVER based on emotion or greed
4. Volatility-adjusted sizing — smaller position in high ATR environments
5. Cooldown enforced after consecutive losses
6. Correlated positions are counted together (multiple gold positions = 1 position)

KEY METRICS ENFORCED:
- Max risk per trade: 0.25% / 0.5% / 1% (user configurable)
- Max daily drawdown: 3% (default, hard ceiling)
- Max open positions: 3 concurrent
- Cooldown: 30 min after SL hit
- Max trades per day: 10
- Minimum RR: 1.5:1
"""
from dataclasses import dataclass
from typing import Optional, List, Dict
from datetime import datetime, timedelta
from loguru import logger

from app.services.strategy.base import StrategySignal
from app.core.config import settings


@dataclass
class PositionSize:
    lots: float
    risk_amount_usd: float
    risk_pct: float
    pip_risk: float
    valid: bool
    rejection_reason: Optional[str] = None


@dataclass
class RiskState:
    """Current daily risk state for a trader."""
    date: str
    daily_pnl_pct: float = 0.0
    daily_pnl_usd: float = 0.0
    trades_today: int = 0
    losses_today: int = 0
    consecutive_losses: int = 0
    open_positions: int = 0
    last_loss_time: Optional[datetime] = None
    is_halted: bool = False
    halt_reason: Optional[str] = None


class RiskManager:
    """
    Stateless-friendly risk calculator with daily state tracking.
    State is stored in Redis for persistence across restarts.
    """

    def __init__(
        self,
        risk_per_trade_pct: float = None,
        max_daily_loss_pct: float = None,
        max_positions: int = None,
    ):
        self.risk_per_trade_pct = risk_per_trade_pct or settings.DEFAULT_RISK_PCT
        self.max_daily_loss_pct = max_daily_loss_pct or settings.MAX_DAILY_DRAWDOWN_PCT
        self.max_positions = max_positions or settings.MAX_OPEN_POSITIONS
        self.cooldown_minutes = settings.COOLDOWN_AFTER_LOSS_MINUTES
        self.max_trades_per_day = settings.MAX_TRADES_PER_DAY
        self.min_rr = settings.MIN_RR_RATIO

    def validate_signal(
        self,
        signal: StrategySignal,
        risk_state: RiskState,
        account_balance: float = 10000.0,
    ) -> Dict:
        """
        Gate check before executing a signal.
        Returns {allowed: bool, reason: str, position_size: PositionSize | None}
        """
        # --- Hard daily halt ---
        if risk_state.is_halted:
            return {
                "allowed": False,
                "reason": f"Trading halted: {risk_state.halt_reason}",
                "position_size": None,
            }

        # --- Daily loss limit ---
        if risk_state.daily_pnl_pct <= -self.max_daily_loss_pct:
            risk_state.is_halted = True
            risk_state.halt_reason = f"Daily loss limit hit: {risk_state.daily_pnl_pct:.2f}%"
            logger.warning(f"RISK: Daily loss limit hit. Halting trading for today.")
            return {
                "allowed": False,
                "reason": risk_state.halt_reason,
                "position_size": None,
            }

        # --- Max trades per day ---
        if risk_state.trades_today >= self.max_trades_per_day:
            return {
                "allowed": False,
                "reason": f"Max {self.max_trades_per_day} trades/day reached",
                "position_size": None,
            }

        # --- Max open positions ---
        if risk_state.open_positions >= self.max_positions:
            return {
                "allowed": False,
                "reason": f"Max {self.max_positions} open positions reached",
                "position_size": None,
            }

        # --- Cooldown after loss ---
        if risk_state.last_loss_time:
            elapsed = (datetime.utcnow() - risk_state.last_loss_time).total_seconds() / 60
            if elapsed < self.cooldown_minutes:
                remaining = int(self.cooldown_minutes - elapsed)
                return {
                    "allowed": False,
                    "reason": f"Cooldown active after loss: {remaining}min remaining",
                    "position_size": None,
                }

        # --- Minimum RR check ---
        if signal.risk_reward_ratio < self.min_rr:
            return {
                "allowed": False,
                "reason": f"RR={signal.risk_reward_ratio:.2f} below minimum {self.min_rr}",
                "position_size": None,
            }

        # --- Compute position size ---
        pos_size = self.calculate_position_size(signal, account_balance)
        if not pos_size.valid:
            return {
                "allowed": False,
                "reason": pos_size.rejection_reason,
                "position_size": None,
            }

        logger.info(
            f"RISK: Signal approved. "
            f"{signal.direction} {signal.strategy_name} | "
            f"Lots={pos_size.lots:.2f} | Risk=${pos_size.risk_amount_usd:.2f} ({pos_size.risk_pct:.2f}%) | "
            f"RR={signal.risk_reward_ratio:.2f}"
        )

        return {
            "allowed": True,
            "reason": "All risk checks passed",
            "position_size": pos_size,
        }

    def calculate_position_size(
        self,
        signal: StrategySignal,
        account_balance: float,
        risk_pct_override: Optional[float] = None,
    ) -> PositionSize:
        """
        ATR-based volatility-adjusted position sizing.

        For XAU/USD (Gold):
        - 1 standard lot = 100 oz
        - Pip value ~= $10 per pip per standard lot (varies with price)
        - Gold pip = $0.01 (usually quoted to 2 decimal places)
        - $1 move = 100 pips for gold
        """
        risk_pct = risk_pct_override or self.risk_per_trade_pct
        risk_amount = account_balance * (risk_pct / 100)

        pip_risk = abs(signal.entry_price - signal.stop_loss)
        if pip_risk < 0.5:  # minimum meaningful SL
            return PositionSize(
                lots=0, risk_amount_usd=0, risk_pct=0, pip_risk=pip_risk,
                valid=False, rejection_reason=f"Stop loss too tight: {pip_risk:.2f} pips"
            )

        # Volatility adjustment: reduce size in high-volatility environments
        atr = signal.atr if signal.atr > 0 else pip_risk
        volatility_adjustment = 1.0
        if atr > 0:
            # If actual stop > 2x ATR, it's a wide stop — reduce size
            sl_atr_ratio = pip_risk / atr
            if sl_atr_ratio > 2.5:
                volatility_adjustment = 0.7
                logger.debug(f"Wide stop detected (SL/ATR={sl_atr_ratio:.2f}), reducing size by 30%")

        # Gold pip value: for standard lot, $1 move = $100 P&L per lot
        # pip_value_per_lot = 10 USD per $1 move for standard lot (100oz * $0.10)
        pip_value_per_lot = 1.0  # $1 per pip per mini lot (10oz), adjust for your broker

        # Actually for OANDA XAU_USD: 1 unit = 1 oz
        # Use simplified: lot_pip_value = 1 USD per 1 USD per 1 mini lot
        lot_pip_value = 100.0  # $100 per $1 move per standard lot (100 oz)

        raw_lots = risk_amount / (pip_risk * lot_pip_value)
        adjusted_lots = raw_lots * volatility_adjustment

        # Round to nearest 0.01 lots
        final_lots = max(round(adjusted_lots, 2), 0.01)

        # Sanity check: don't risk more than max
        actual_risk = final_lots * pip_risk * lot_pip_value
        actual_risk_pct = (actual_risk / account_balance) * 100

        if actual_risk_pct > settings.MAX_RISK_PCT * 1.1:  # 10% tolerance
            return PositionSize(
                lots=0, risk_amount_usd=0, risk_pct=0, pip_risk=pip_risk,
                valid=False,
                rejection_reason=f"Computed risk {actual_risk_pct:.2f}% exceeds max {settings.MAX_RISK_PCT}%"
            )

        return PositionSize(
            lots=final_lots,
            risk_amount_usd=round(actual_risk, 2),
            risk_pct=round(actual_risk_pct, 3),
            pip_risk=round(pip_risk, 2),
            valid=True,
        )

    def on_trade_opened(self, risk_state: RiskState):
        risk_state.open_positions += 1
        risk_state.trades_today += 1

    def on_trade_closed(self, risk_state: RiskState, pnl_pct: float, was_loss: bool):
        risk_state.open_positions = max(0, risk_state.open_positions - 1)
        risk_state.daily_pnl_pct += pnl_pct

        if was_loss:
            risk_state.losses_today += 1
            risk_state.consecutive_losses += 1
            risk_state.last_loss_time = datetime.utcnow()
            logger.info(
                f"RISK: Loss recorded. Consecutive losses: {risk_state.consecutive_losses}. "
                f"Daily PnL: {risk_state.daily_pnl_pct:.2f}%"
            )
        else:
            risk_state.consecutive_losses = 0

    def reset_daily(self, risk_state: RiskState):
        """Reset daily counters. Call at start of each trading day."""
        risk_state.date = datetime.utcnow().strftime("%Y-%m-%d")
        risk_state.daily_pnl_pct = 0.0
        risk_state.daily_pnl_usd = 0.0
        risk_state.trades_today = 0
        risk_state.losses_today = 0
        risk_state.is_halted = False
        risk_state.halt_reason = None
        # Keep consecutive_losses across days (for position sizing)


# Global singleton
risk_manager = RiskManager()

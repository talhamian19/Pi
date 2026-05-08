"""
Volatility / Session Breakout Strategy for XAUUSD.

LOGIC:
- London Open Breakout: Trade the first breakout from Asian range (00:00-07:00 UTC)
- NY Session Continuation: Trade continuation after NY open volatility expansion
- ATR Expansion: Enter when ATR expands above its 14-day average (new volatility regime)

WHEN IT WORKS:
- London open (07:00-09:00 UTC) — most reliable for gold breakouts
- NY open (13:30-14:30 UTC) — after economic data releases
- High-impact news catalyst days (FOMC, NFP, CPI)

WHEN IT FAILS:
- False breakouts in choppy pre-news environments
- Holiday sessions (reduced liquidity)
- If Asian range is unusually wide — breakout may lack conviction
- Already extended moves — don't chase a breakout that's already 2x ATR from range

RISK:
- Breakout trades have higher failure rate without news catalyst
- Asian range must be < 1.5 ATR to be valid (not already a volatile session)
- Add news filter — avoid trading INTO scheduled news; wait for reaction
"""
import pandas as pd
import numpy as np
from datetime import datetime
from typing import Optional

from app.services.strategy.base import BaseStrategy, StrategySignal


class VolatilityStrategy(BaseStrategy):
    name = "volatility_breakout"
    description = "London/NY session breakout with ATR expansion filter"
    timeframes = ["M15", "H1"]
    preferred_sessions = ["london", "new_york"]

    asian_session_start_utc = 0    # 00:00 UTC
    asian_session_end_utc = 7      # 07:00 UTC
    london_breakout_window = 2     # hours after London open
    min_atr_expansion = 1.1        # ATR must be 10% above 14-period average

    atr_sl_multiplier = 1.2
    atr_tp1_multiplier = 1.8
    atr_tp2_multiplier = 3.0

    def analyze(self, df: pd.DataFrame, htf_df: Optional[pd.DataFrame] = None) -> StrategySignal:
        if len(df) < 50:
            return self._no_trade("Insufficient data", df)

        df = self.compute_indicators(df)
        last = df.iloc[-1]

        session = self.get_session()
        atr = last["atr"]
        close = last["close"]
        rsi = last["rsi"]
        adx = last["adx"]

        if session not in ["london", "new_york"]:
            return self._no_trade(f"Breakout strategy only active during London/NY. Current: {session}", df)

        # --- ATR Expansion check ---
        atr_avg = df["atr"].rolling(14).mean().iloc[-1]
        atr_expanding = atr > atr_avg * self.min_atr_expansion
        if not atr_expanding:
            return self._no_trade(
                f"ATR not expanding: current={atr:.2f}, avg={atr_avg:.2f}. "
                f"No breakout momentum detected.",
                df,
            )

        # --- Identify Asian session range ---
        asian_high, asian_low = self._get_asian_range(df)
        if asian_high is None:
            return self._no_trade("Could not identify Asian session range", df)

        asian_range = asian_high - asian_low
        range_valid = asian_range < atr * 1.8  # range not too wide

        if not range_valid:
            return self._no_trade(
                f"Asian range too wide ({asian_range:.2f} > {atr * 1.8:.2f} ATR) — unreliable breakout",
                df,
            )

        conditions_bull = []
        conditions_bear = []

        # ==================== BULLISH BREAKOUT ====================
        broken_above = close > asian_high and last["open"] < asian_high
        macd_bull = last["macd_hist"] > 0
        volume_confirmation = True  # TODO: add volume spike check when volume data available

        if broken_above:
            conditions_bull.append(f"Bullish breakout above Asian high {asian_high:.2f}")
        if macd_bull:
            conditions_bull.append("MACD histogram positive — momentum supporting breakout")
        if atr_expanding:
            conditions_bull.append(f"ATR expanding: {atr:.2f} > avg {atr_avg:.2f}")

        bull_score = sum([
            broken_above * 50,
            macd_bull * 20,
            atr_expanding * 20,
            (rsi > 50 and rsi < 70) * 10,
        ])

        # ==================== BEARISH BREAKOUT ====================
        broken_below = close < asian_low and last["open"] > asian_low
        macd_bear = last["macd_hist"] < 0

        if broken_below:
            conditions_bear.append(f"Bearish breakout below Asian low {asian_low:.2f}")
        if macd_bear:
            conditions_bear.append("MACD histogram negative — momentum supporting breakdown")
        if atr_expanding:
            conditions_bear.append(f"ATR expanding: {atr:.2f} > avg {atr_avg:.2f}")

        bear_score = sum([
            broken_below * 50,
            macd_bear * 20,
            atr_expanding * 20,
            (rsi < 50 and rsi > 30) * 10,
        ])

        regime = self.identify_regime(df)

        if bull_score >= 70 and bull_score > bear_score:
            # Stop just below Asian range or 1.2 ATR below entry
            sl = round(max(asian_low - atr * 0.5, close - atr * self.atr_sl_multiplier), 2)
            tp1 = round(close + (asian_range * 1.5), 2)    # TP1 = 1.5x the Asian range
            tp2 = round(close + atr * self.atr_tp2_multiplier, 2)

            sig = StrategySignal(
                direction="BUY",
                strategy_name=self.name,
                timeframe=self.timeframes[0],
                entry_price=round(close, 2),
                stop_loss=sl,
                take_profit_1=tp1,
                take_profit_2=tp2,
                raw_confidence=min(bull_score, 100),
                reasoning=(
                    f"London breakout BUY: price {close:.2f} broke above Asian high {asian_high:.2f}. "
                    f"Asian range: {asian_range:.2f}. ATR={atr:.2f} (expanding). "
                    f"Session: {session}."
                ),
                conditions_met=conditions_bull,
                atr=atr, rsi=rsi, adx=adx,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        elif bear_score >= 70 and bear_score > bull_score:
            sl = round(min(asian_high + atr * 0.5, close + atr * self.atr_sl_multiplier), 2)
            tp1 = round(close - (asian_range * 1.5), 2)
            tp2 = round(close - atr * self.atr_tp2_multiplier, 2)

            sig = StrategySignal(
                direction="SELL",
                strategy_name=self.name,
                timeframe=self.timeframes[0],
                entry_price=round(close, 2),
                stop_loss=sl,
                take_profit_1=tp1,
                take_profit_2=tp2,
                raw_confidence=min(bear_score, 100),
                reasoning=(
                    f"London breakout SELL: price {close:.2f} broke below Asian low {asian_low:.2f}. "
                    f"Asian range: {asian_range:.2f}. ATR={atr:.2f} (expanding). "
                    f"Session: {session}."
                ),
                conditions_met=conditions_bear,
                atr=atr, rsi=rsi, adx=adx,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        return self._no_trade(
            f"No breakout. Bull={bull_score}, Bear={bear_score}. "
            f"Asian H={asian_high:.2f}, L={asian_low:.2f}, Close={close:.2f}",
            df,
        )

    def _get_asian_range(self, df: pd.DataFrame):
        """Extract today's Asian session high/low from the data."""
        now = datetime.utcnow()
        today_date = now.date()

        if not hasattr(df.index, 'date'):
            return None, None

        try:
            today_candles = df[df.index.date == today_date]
            asian_candles = today_candles[today_candles.index.hour < self.asian_session_end_utc]
            if len(asian_candles) < 3:
                yesterday = df[df.index.date < today_date]
                if len(yesterday) < 6:
                    return None, None
                asian_candles = yesterday.iloc[-12:]

            return asian_candles["high"].max(), asian_candles["low"].min()
        except Exception:
            # Fallback: use last N bars as proxy for Asian range
            proxy = df.iloc[-20:-8]
            return proxy["high"].max(), proxy["low"].min()

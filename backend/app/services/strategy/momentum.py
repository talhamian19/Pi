"""
Momentum Strategy for XAUUSD.

LOGIC:
- MACD crossover with ADX trend strength
- Volume profile spike (when volume data available)
- Multi-bar momentum (consecutive closes in same direction)
- ADX DI crossover confirmation

WHEN IT WORKS:
- After catalyst events (news-driven momentum)
- Mid-session continuations
- When combined with trend-following bias

WHEN IT FAILS:
- MACD is a LAGGING indicator — entries can be late in a fast move
- High ADX without momentum can be exhaustion
- Divergence trades (MACD vs price) fail frequently

RISK:
- Pure momentum is trend-following in nature
- Combine with structure (support/resistance) for better entries
- Avoid momentum trades in thin/overnight markets
"""
import pandas as pd
import numpy as np
from typing import Optional

from app.services.strategy.base import BaseStrategy, StrategySignal


class MomentumStrategy(BaseStrategy):
    name = "momentum"
    description = "MACD + ADX momentum with multi-bar confirmation"
    timeframes = ["M15", "H1"]
    preferred_sessions = ["london", "new_york"]

    min_adx = 22.0
    macd_hist_min = 0.0    # histogram must be positive/negative
    consecutive_bars = 3   # minimum consecutive closes in direction
    atr_sl_multiplier = 1.5
    atr_tp1_multiplier = 2.0
    atr_tp2_multiplier = 3.5

    def analyze(self, df: pd.DataFrame, htf_df: Optional[pd.DataFrame] = None) -> StrategySignal:
        if len(df) < 30:
            return self._no_trade("Insufficient data", df)

        df = self.compute_indicators(df)
        last = df.iloc[-1]
        session = self.get_session()
        regime = self.identify_regime(df)

        atr = last["atr"]
        adx = last["adx"]
        rsi = last["rsi"]
        close = last["close"]
        macd = last["macd"]
        macd_signal = last["macd_signal"]
        macd_hist = last["macd_hist"]
        prev_hist = df.iloc[-2]["macd_hist"]
        prev2_hist = df.iloc[-3]["macd_hist"]

        if session not in ["london", "new_york", "overlap_close"]:
            return self._no_trade(f"Momentum only active London/NY. Current: {session}", df)

        if adx < self.min_adx:
            return self._no_trade(f"ADX={adx:.1f} too low for momentum trade", df)

        # Count consecutive bullish/bearish closes
        recent_closes = df["close"].iloc[-self.consecutive_bars:]
        recent_opens = df["open"].iloc[-self.consecutive_bars:]
        bull_consecutive = all(c > o for c, o in zip(recent_closes, recent_opens))
        bear_consecutive = all(c < o for c, o in zip(recent_closes, recent_opens))

        # MACD crossover (histogram flipping positive)
        macd_cross_bull = macd_hist > 0 and prev_hist <= 0
        macd_cross_bear = macd_hist < 0 and prev_hist >= 0
        macd_hist_increasing = macd_hist > prev_hist > prev2_hist
        macd_hist_decreasing = macd_hist < prev_hist < prev2_hist

        conditions_bull = []
        conditions_bear = []

        if bull_consecutive:
            conditions_bull.append(f"{self.consecutive_bars} consecutive bullish candles")
        if macd_cross_bull:
            conditions_bull.append("MACD crossover bullish")
        if macd_hist_increasing:
            conditions_bull.append("MACD histogram expanding bullishly")
        if adx > self.min_adx:
            conditions_bull.append(f"ADX={adx:.1f} confirms trend strength")

        if bear_consecutive:
            conditions_bear.append(f"{self.consecutive_bars} consecutive bearish candles")
        if macd_cross_bear:
            conditions_bear.append("MACD crossover bearish")
        if macd_hist_decreasing:
            conditions_bear.append("MACD histogram expanding bearishly")

        bull_score = sum([
            bull_consecutive * 25,
            macd_cross_bull * 30,
            macd_hist_increasing * 25,
            (adx > 25) * 10,
            (rsi > 50 and rsi < 70) * 10,
        ])

        bear_score = sum([
            bear_consecutive * 25,
            macd_cross_bear * 30,
            macd_hist_decreasing * 25,
            (adx > 25) * 10,
            (rsi < 50 and rsi > 30) * 10,
        ])

        swing_low = df["low"].iloc[-15:].min()
        swing_high = df["high"].iloc[-15:].max()

        if bull_score >= 65 and bull_score > bear_score:
            sl = round(swing_low - atr * 0.5, 2)
            tp1 = round(close + atr * self.atr_tp1_multiplier, 2)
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
                    f"Bullish momentum: MACD_hist={macd_hist:.3f}, ADX={adx:.1f}. "
                    f"{'MACD crossover occurred. ' if macd_cross_bull else ''}"
                    f"{'Consecutive bullish bars. ' if bull_consecutive else ''}"
                    f"RSI={rsi:.1f}. Session: {session}."
                ),
                conditions_met=conditions_bull,
                atr=atr, rsi=rsi, adx=adx,
                macd_signal=macd_signal,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        elif bear_score >= 65 and bear_score > bull_score:
            sl = round(swing_high + atr * 0.5, 2)
            tp1 = round(close - atr * self.atr_tp1_multiplier, 2)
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
                    f"Bearish momentum: MACD_hist={macd_hist:.3f}, ADX={adx:.1f}. "
                    f"{'MACD crossover occurred. ' if macd_cross_bear else ''}"
                    f"RSI={rsi:.1f}. Session: {session}."
                ),
                conditions_met=conditions_bear,
                atr=atr, rsi=rsi, adx=adx,
                macd_signal=macd_signal,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        return self._no_trade(
            f"No momentum signal. Bull={bull_score}, Bear={bear_score}, ADX={adx:.1f}",
            df,
        )

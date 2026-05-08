"""
Smart Money Concepts (SMC) Strategy for XAUUSD.

LOGIC:
- Identify liquidity sweeps (stop hunts above/below session highs/lows)
- Detect order blocks (last bearish candle before a bullish move or vice versa)
- Identify Fair Value Gaps (FVG) — imbalanced price areas
- Use session opens (London, NY) as reference points

WHEN IT WORKS:
- After liquidity sweeps above obvious stop clusters
- When price returns to fill an FVG at a key level
- During institutional session opens (London 07:00-08:00 UTC, NY 13:30-14:30 UTC)
- When higher timeframe structure supports the direction

WHEN IT FAILS:
- In strongly trending markets (liquidity keeps getting swept in one direction)
- During low-liquidity sessions — Asian session fakeouts are unreliable
- Very small FVGs in fast markets get filled immediately
- Order blocks from very old price action lose relevance

RISK:
- SMC is inherently discretionary. Automated detection has limitations.
- Automated code cannot replicate full human SMC analysis
- Use as confirmation tool alongside other strategies
- Sweep detection window (20 bars) may miss micro-sweeps
"""
import pandas as pd
import numpy as np
from typing import Optional, Tuple

from app.services.strategy.base import BaseStrategy, StrategySignal


class SmartMoneyStrategy(BaseStrategy):
    name = "smart_money"
    description = "Liquidity sweeps, order blocks, and fair value gaps"
    timeframes = ["M15", "H1"]
    preferred_sessions = ["london", "new_york"]

    sweep_lookback = 20        # bars to look back for swing highs/lows
    fvg_min_size_atr = 0.3     # minimum FVG size in ATR multiples
    ob_lookback = 10           # bars to identify order blocks
    atr_sl_multiplier = 1.0
    atr_tp1_multiplier = 2.0
    atr_tp2_multiplier = 3.5

    def analyze(self, df: pd.DataFrame, htf_df: Optional[pd.DataFrame] = None) -> StrategySignal:
        if len(df) < 50:
            return self._no_trade("Insufficient data for SMC analysis", df)

        df = self.compute_indicators(df)
        last = df.iloc[-1]

        session = self.get_session()
        regime = self.identify_regime(df)
        atr = last["atr"]

        # SMC is best in active sessions
        if session not in ["london", "new_york", "overlap_close"]:
            return self._no_trade(f"SMC strategy only active during London/NY session. Current: {session}", df)

        # --- Detect key levels ---
        swing_high, swing_low = self._find_swing_levels(df)
        fvg_bull, fvg_bear = self._find_fair_value_gaps(df, atr)
        ob_bull, ob_bear = self._find_order_blocks(df)
        liquidity_sweep_bull, liquidity_sweep_bear = self._detect_liquidity_sweep(df, swing_high, swing_low)

        close = last["close"]
        rsi = last["rsi"]
        adx = last["adx"]

        # ==================== BULLISH SMC SETUP ====================
        # 1. Liquidity sweep below swing low (stop hunt completed)
        # 2. Price returns above swept level (rejection)
        # 3. Optional: FVG or OB below current price to support
        conditions_bull = []
        conditions_bear = []

        if liquidity_sweep_bull:
            conditions_bull.append(f"Bullish liquidity sweep detected (swept below {swing_low:.2f})")
        if fvg_bull and close > fvg_bull[0]:
            conditions_bull.append(f"Bullish FVG support at {fvg_bull[0]:.2f}-{fvg_bull[1]:.2f}")
        if ob_bull and close > ob_bull:
            conditions_bull.append(f"Bullish order block at {ob_bull:.2f}")
        if rsi < 50:
            conditions_bull.append(f"RSI={rsi:.1f} has upside room")

        bull_score = sum([
            liquidity_sweep_bull * 45,
            (fvg_bull is not None and close > fvg_bull[0]) * 25,
            (ob_bull is not None and close > ob_bull) * 20,
            (rsi < 55) * 10,
        ])

        if liquidity_sweep_bear:
            conditions_bear.append(f"Bearish liquidity sweep detected (swept above {swing_high:.2f})")
        if fvg_bear and close < fvg_bear[1]:
            conditions_bear.append(f"Bearish FVG resistance at {fvg_bear[0]:.2f}-{fvg_bear[1]:.2f}")
        if ob_bear and close < ob_bear:
            conditions_bear.append(f"Bearish order block at {ob_bear:.2f}")

        bear_score = sum([
            liquidity_sweep_bear * 45,
            (fvg_bear is not None and close < fvg_bear[1]) * 25,
            (ob_bear is not None and close < ob_bear) * 20,
            (rsi > 45) * 10,
        ])

        if bull_score >= 65 and bull_score > bear_score:
            sl = round(df["low"].iloc[-5:].min() - atr * self.atr_sl_multiplier, 2)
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
                    f"SMC bullish: liquidity sweep below {swing_low:.2f} completed. "
                    f"Price reclaimed level at {close:.2f}. "
                    f"FVG: {fvg_bull}. OB: {ob_bull:.2f if ob_bull else 'N/A'}. "
                    f"Session: {session}."
                ),
                conditions_met=conditions_bull,
                atr=atr, rsi=rsi, adx=adx,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        elif bear_score >= 65 and bear_score > bull_score:
            sl = round(df["high"].iloc[-5:].max() + atr * self.atr_sl_multiplier, 2)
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
                    f"SMC bearish: liquidity sweep above {swing_high:.2f} completed. "
                    f"Price rejected at {close:.2f}. "
                    f"FVG: {fvg_bear}. OB: {ob_bear:.2f if ob_bear else 'N/A'}. "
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
            f"No SMC setup. Bull={bull_score}, Bear={bear_score}. Sweep_bull={liquidity_sweep_bull}, Sweep_bear={liquidity_sweep_bear}",
            df,
        )

    def _find_swing_levels(self, df: pd.DataFrame) -> Tuple[float, float]:
        window = self.sweep_lookback
        recent = df.iloc[-window:]
        swing_high = recent["high"].max()
        swing_low = recent["low"].min()
        return swing_high, swing_low

    def _detect_liquidity_sweep(
        self, df: pd.DataFrame, swing_high: float, swing_low: float
    ) -> Tuple[bool, bool]:
        """
        A liquidity sweep is: price briefly exceeded the swing level
        in the last 3 candles but CLOSED back below/above it.
        """
        recent = df.iloc[-4:-1]
        last = df.iloc[-1]

        # Bullish sweep: one of recent candles wicked below swing_low but closed above it
        swept_low = any(
            (row["low"] < swing_low * 0.9995) and (row["close"] > swing_low)
            for _, row in recent.iterrows()
        )
        # Current price above the swept level = confirmation
        bullish_sweep = swept_low and last["close"] > swing_low

        # Bearish sweep: wicked above swing_high but closed below it
        swept_high = any(
            (row["high"] > swing_high * 1.0005) and (row["close"] < swing_high)
            for _, row in recent.iterrows()
        )
        bearish_sweep = swept_high and last["close"] < swing_high

        return bullish_sweep, bearish_sweep

    def _find_fair_value_gaps(
        self, df: pd.DataFrame, atr: float
    ) -> Tuple[Optional[Tuple], Optional[Tuple]]:
        """
        FVG = 3-candle pattern where candle[0].high < candle[2].low (bullish)
        or candle[0].low > candle[2].high (bearish).
        """
        min_size = atr * self.fvg_min_size_atr
        fvg_bull = None
        fvg_bear = None

        for i in range(len(df) - 4, len(df) - 1):
            if i < 2:
                continue
            c0 = df.iloc[i - 2]
            c2 = df.iloc[i]

            bull_gap = c2["low"] - c0["high"]
            if bull_gap >= min_size and fvg_bull is None:
                fvg_bull = (c0["high"], c2["low"])

            bear_gap = c0["low"] - c2["high"]
            if bear_gap >= min_size and fvg_bear is None:
                fvg_bear = (c2["high"], c0["low"])

        return fvg_bull, fvg_bear

    def _find_order_blocks(self, df: pd.DataFrame) -> Tuple[Optional[float], Optional[float]]:
        """
        Order block = last bearish candle before a strong bullish move (bullish OB)
        or last bullish candle before a strong bearish move (bearish OB).
        """
        ob_bull = None
        ob_bear = None
        lookback = self.ob_lookback

        for i in range(len(df) - lookback, len(df) - 2):
            if i < 1:
                continue
            candle = df.iloc[i]
            next_candle = df.iloc[i + 1]

            # Bullish OB: bearish candle followed by strong bullish move
            if candle["close"] < candle["open"]:  # bearish candle
                if next_candle["close"] > candle["high"] * 1.001:  # strong move up
                    ob_bull = candle["low"]  # OB support is the low of the bearish candle

            # Bearish OB: bullish candle followed by strong bearish move
            if candle["close"] > candle["open"]:  # bullish candle
                if next_candle["close"] < candle["low"] * 0.999:  # strong move down
                    ob_bear = candle["high"]  # OB resistance is the high of the bullish candle

        return ob_bull, ob_bear

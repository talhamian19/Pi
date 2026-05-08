"""
Mean Reversion Strategy for XAUUSD.

LOGIC:
- RSI extreme readings (< 30 oversold, > 70 overbought)
- Price at Bollinger Band extremes (outside 2σ)
- VWAP deviation for intraday mean reversion
- Requires ranging market regime

WHEN IT WORKS:
- Ranging / sideways markets
- Overbought/oversold extensions in no-trend environments
- Asian session range trading
- After sharp spike moves (fakeouts)

WHEN IT FAILS:
- CRITICAL: In strong trending markets RSI can stay oversold/overbought for extended periods
- Never use this against a strong trend (ADX > 30)
- False signals near major support/resistance levels that break
- High-impact news events override mean reversion

RISK:
- Mean reversion trades have lower RR by nature — require high win rate
- Never fight a strong trend. This strategy turns off when ADX > 28
- Use tight stops and quick TP targets
"""
import pandas as pd
import numpy as np
from typing import Optional

from app.services.strategy.base import BaseStrategy, StrategySignal


class MeanReversionStrategy(BaseStrategy):
    name = "mean_reversion"
    description = "RSI extremes + Bollinger Band bounce with VWAP"
    timeframes = ["M15", "H1"]
    preferred_sessions = ["asian", "london", "new_york"]

    rsi_oversold = 28
    rsi_overbought = 72
    bb_entry_threshold = 0.05    # price must be within 5% of band extreme
    max_adx = 28.0               # do NOT trade mean reversion above this ADX
    atr_sl_multiplier = 1.2
    atr_tp1_multiplier = 1.5
    atr_tp2_multiplier = 2.5

    def analyze(self, df: pd.DataFrame, htf_df: Optional[pd.DataFrame] = None) -> StrategySignal:
        if len(df) < 50:
            return self._no_trade("Insufficient data", df)

        df = self.compute_indicators(df)
        last = df.iloc[-1]
        prev = df.iloc[-2]
        prev2 = df.iloc[-3]

        session = self.get_session()
        regime = self.identify_regime(df)

        atr = last["atr"]
        adx = last["adx"]
        rsi = last["rsi"]
        close = last["close"]
        bb_upper = last["bb_upper"]
        bb_lower = last["bb_lower"]
        bb_mid = last["bb_mid"]
        bb_pct = last["bb_pct"]
        vwap = last["vwap"]

        # --- Hard filter: don't counter-trade strong trends ---
        if adx > self.max_adx:
            return self._no_trade(
                f"ADX={adx:.1f} > {self.max_adx} — strong trend detected, mean reversion disabled",
                df,
            )

        # --- RSI momentum confirmation ---
        rsi_turning_up = (rsi > prev["rsi"]) and (prev["rsi"] < prev2["rsi"] or prev["rsi"] <= self.rsi_oversold + 3)
        rsi_turning_down = (rsi < prev["rsi"]) and (prev["rsi"] > prev2["rsi"] or prev["rsi"] >= self.rsi_overbought - 3)

        # ==================== BUY (oversold bounce) ====================
        at_lower_bb = bb_pct < 0.1 or close < bb_lower * 1.002
        rsi_oversold_condition = rsi < self.rsi_oversold
        rsi_starting_to_recover = rsi > prev["rsi"]
        macd_divergence_bull = last["macd_hist"] > prev["macd_hist"]
        price_below_vwap = close < vwap

        buy_conditions = []
        buy_conditions_failed = []

        if rsi_oversold_condition:
            buy_conditions.append(f"RSI={rsi:.1f} in oversold zone (<{self.rsi_oversold})")
        else:
            buy_conditions_failed.append(f"RSI={rsi:.1f} not oversold")

        if at_lower_bb:
            buy_conditions.append(f"Price at/below lower Bollinger Band")
        else:
            buy_conditions_failed.append("Price not at lower Bollinger Band")

        if rsi_starting_to_recover:
            buy_conditions.append("RSI turning up — momentum recovering")
        else:
            buy_conditions_failed.append("RSI still declining")

        if macd_divergence_bull:
            buy_conditions.append("MACD histogram rising — bullish divergence building")

        buy_score = sum([
            rsi_oversold_condition * 35,
            at_lower_bb * 30,
            rsi_starting_to_recover * 20,
            macd_divergence_bull * 10,
            price_below_vwap * 5,
        ])

        # ==================== SELL (overbought rejection) ====================
        at_upper_bb = bb_pct > 0.9 or close > bb_upper * 0.998
        rsi_overbought_condition = rsi > self.rsi_overbought
        rsi_starting_to_drop = rsi < prev["rsi"]
        macd_divergence_bear = last["macd_hist"] < prev["macd_hist"]
        price_above_vwap = close > vwap

        sell_conditions = []

        if rsi_overbought_condition:
            sell_conditions.append(f"RSI={rsi:.1f} in overbought zone (>{self.rsi_overbought})")
        if at_upper_bb:
            sell_conditions.append("Price at/above upper Bollinger Band")
        if rsi_starting_to_drop:
            sell_conditions.append("RSI turning down — momentum fading")
        if macd_divergence_bear:
            sell_conditions.append("MACD histogram declining — bearish divergence")

        sell_score = sum([
            rsi_overbought_condition * 35,
            at_upper_bb * 30,
            rsi_starting_to_drop * 20,
            macd_divergence_bear * 10,
            price_above_vwap * 5,
        ])

        # ==================== SIGNAL DECISION ====================
        if buy_score >= 65 and buy_score > sell_score:
            sl = round(low_with_buffer := (df["low"].iloc[-5:].min() - atr * self.atr_sl_multiplier), 2)
            tp1 = round(bb_mid, 2)                                 # TP1 = BB midline
            tp2 = round(close + atr * self.atr_tp2_multiplier, 2)  # TP2 extended

            sig = StrategySignal(
                direction="BUY",
                strategy_name=self.name,
                timeframe=self.timeframes[0],
                entry_price=round(close, 2),
                stop_loss=sl,
                take_profit_1=tp1,
                take_profit_2=tp2,
                raw_confidence=min(buy_score, 100),
                reasoning=(
                    f"Oversold mean reversion: RSI={rsi:.1f}, price at lower BB. "
                    f"VWAP={vwap:.2f}. ADX={adx:.1f} (ranging). "
                    f"Targeting BB midline reversion at {tp1:.2f}."
                ),
                conditions_met=buy_conditions,
                conditions_failed=buy_conditions_failed,
                atr=atr, rsi=rsi, adx=adx,
                bb_position=bb_pct,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        elif sell_score >= 65 and sell_score > buy_score:
            sl = round(df["high"].iloc[-5:].max() + atr * self.atr_sl_multiplier, 2)
            tp1 = round(bb_mid, 2)
            tp2 = round(close - atr * self.atr_tp2_multiplier, 2)

            sig = StrategySignal(
                direction="SELL",
                strategy_name=self.name,
                timeframe=self.timeframes[0],
                entry_price=round(close, 2),
                stop_loss=sl,
                take_profit_1=tp1,
                take_profit_2=tp2,
                raw_confidence=min(sell_score, 100),
                reasoning=(
                    f"Overbought mean reversion: RSI={rsi:.1f}, price at upper BB. "
                    f"VWAP={vwap:.2f}. ADX={adx:.1f} (ranging). "
                    f"Targeting BB midline reversion at {tp1:.2f}."
                ),
                conditions_met=sell_conditions,
                atr=atr, rsi=rsi, adx=adx,
                bb_position=bb_pct,
                session=session,
                market_regime=regime,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        return self._no_trade(
            f"No clear mean reversion setup. RSI={rsi:.1f}, BB_pct={bb_pct:.2f}, ADX={adx:.1f}",
            df,
        )

"""
Trend Following Strategy for XAUUSD.

LOGIC:
- Requires EMA alignment (8 > 21 > 50 for BUY, reversed for SELL)
- ADX > 25 confirms trend strength
- Entry on pullback to EMA21 or EMA50
- Stop below recent swing low / ATR
- TP at 2x and 3x risk

WHEN IT WORKS:
- Strong trending markets (London breakout, NY continuation)
- After major economic catalysts
- Post-consolidation breakouts

WHEN IT FAILS:
- Ranging/choppy markets (whipsaws on EMA crosses)
- Low volatility / Asian session drift
- News reversal — strong trends can reverse instantly on high-impact news
- High ADX can also mean end of trend — use with care

RISK:
- Does NOT work in ranging markets. ADX < 20 = skip
- EMA alignment alone is insufficient — always require ADX confirmation
- Lagging by nature — never enter at the exact high/low
"""
import pandas as pd
import numpy as np
from typing import Optional
from datetime import timedelta

from app.services.strategy.base import BaseStrategy, StrategySignal


class TrendFollowingStrategy(BaseStrategy):
    name = "trend_following"
    description = "EMA alignment + ADX confirmation trend strategy"
    timeframes = ["H1", "H4"]
    preferred_sessions = ["london", "new_york"]

    atr_sl_multiplier = 1.5
    atr_tp1_multiplier = 2.0
    atr_tp2_multiplier = 3.0
    min_adx = 25.0
    pullback_zone_atr = 0.5   # entry within 0.5 ATR of EMA21

    def analyze(self, df: pd.DataFrame, htf_df: Optional[pd.DataFrame] = None) -> StrategySignal:
        if len(df) < 210:
            return self._no_trade("Insufficient data (need 210+ candles for EMA200)", df)

        df = self.compute_indicators(df)
        last = df.iloc[-1]
        prev = df.iloc[-2]

        session = self.get_session()
        regime = self.identify_regime(df)

        # --- Filter: session ---
        if session not in ["london", "new_york", "overlap_close"]:
            return self._no_trade(f"Off-session: {session} — skipping trend entry", df)

        # --- Filter: regime ---
        if regime == "ranging":
            return self._no_trade("Market is ranging (ADX < 20) — trend strategy inactive", df)

        atr = last["atr"]
        adx = last["adx"]
        rsi = last["rsi"]
        close = last["close"]
        ema8 = last["ema8"]
        ema21 = last["ema21"]
        ema50 = last["ema50"]
        ema200 = last["ema200"]

        # --- ADX confirmation ---
        if adx < self.min_adx:
            return self._no_trade(f"ADX={adx:.1f} < {self.min_adx} — trend not strong enough", df)

        # --- HTF bias ---
        htf_bias = "neutral"
        if htf_df is not None and len(htf_df) > 50:
            htf_df = self.compute_indicators(htf_df)
            htf_last = htf_df.iloc[-1]
            if htf_last["ema21"] > htf_last["ema50"] and htf_last["close"] > htf_last["ema50"]:
                htf_bias = "bullish"
            elif htf_last["ema21"] < htf_last["ema50"] and htf_last["close"] < htf_last["ema50"]:
                htf_bias = "bearish"

        conditions_met = []
        conditions_failed = []

        # ==================== BUY SETUP ====================
        ema_bull_aligned = ema8 > ema21 > ema50 > ema200
        price_above_emas = close > ema50
        pullback_to_ema21 = abs(close - ema21) < (atr * self.pullback_zone_atr)
        rsi_not_overbought = rsi < 70
        macd_bull = last["macd_hist"] > 0 or (last["macd_hist"] > prev["macd_hist"])
        htf_confirms_buy = htf_bias in ["bullish", "neutral"]

        if ema_bull_aligned:
            conditions_met.append("EMA bullish alignment (8>21>50>200)")
        else:
            conditions_failed.append("EMA alignment not bullish")

        if price_above_emas:
            conditions_met.append("Price above EMA50")
        else:
            conditions_failed.append("Price below EMA50")

        if rsi_not_overbought:
            conditions_met.append(f"RSI={rsi:.1f} not overbought")
        else:
            conditions_failed.append(f"RSI={rsi:.1f} overbought — avoiding long entry")

        if macd_bull:
            conditions_met.append("MACD histogram bullish")
        else:
            conditions_failed.append("MACD not confirming bullish")

        buy_confidence = sum([
            ema_bull_aligned * 30,
            price_above_emas * 15,
            pullback_to_ema21 * 20,
            rsi_not_overbought * 10,
            macd_bull * 15,
            (htf_confirms_buy and htf_bias == "bullish") * 10,
        ])

        # ==================== SELL SETUP ====================
        ema_bear_aligned = ema8 < ema21 < ema50 < ema200
        price_below_emas = close < ema50
        pullback_to_ema21_short = abs(close - ema21) < (atr * self.pullback_zone_atr)
        rsi_not_oversold = rsi > 30
        macd_bear = last["macd_hist"] < 0 or (last["macd_hist"] < prev["macd_hist"])
        htf_confirms_sell = htf_bias in ["bearish", "neutral"]

        sell_confidence = sum([
            ema_bear_aligned * 30,
            price_below_emas * 15,
            pullback_to_ema21_short * 20,
            rsi_not_oversold * 10,
            macd_bear * 15,
            (htf_confirms_sell and htf_bias == "bearish") * 10,
        ])

        # ==================== SIGNAL DECISION ====================
        swing_low = df["low"].iloc[-20:].min()
        swing_high = df["high"].iloc[-20:].max()

        if buy_confidence >= 60 and buy_confidence > sell_confidence:
            sl = min(swing_low, close - atr * self.atr_sl_multiplier)
            tp1 = close + atr * self.atr_tp1_multiplier
            tp2 = close + atr * self.atr_tp2_multiplier

            if not ema_bull_aligned:
                return self._no_trade("Buy signal rejected: EMA not aligned", df)

            sig = StrategySignal(
                direction="BUY",
                strategy_name=self.name,
                timeframe=self.timeframes[0],
                entry_price=round(close, 2),
                stop_loss=round(sl, 2),
                take_profit_1=round(tp1, 2),
                take_profit_2=round(tp2, 2),
                raw_confidence=min(buy_confidence, 100),
                reasoning=(
                    f"Bullish trend confirmed: EMA8>{ema8:.1f} > EMA21>{ema21:.1f} > EMA50>{ema50:.1f}. "
                    f"ADX={adx:.1f} confirms trend strength. RSI={rsi:.1f}. "
                    f"HTF bias: {htf_bias}. Session: {session}."
                ),
                conditions_met=conditions_met,
                conditions_failed=conditions_failed,
                atr=atr, rsi=rsi, adx=adx,
                macd_signal=last["macd_signal"],
                ema_aligned=ema_bull_aligned,
                session=session,
                market_regime=regime,
                htf_bias=htf_bias,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        elif sell_confidence >= 60 and sell_confidence > buy_confidence:
            sl = max(swing_high, close + atr * self.atr_sl_multiplier)
            tp1 = close - atr * self.atr_tp1_multiplier
            tp2 = close - atr * self.atr_tp2_multiplier

            if not ema_bear_aligned:
                return self._no_trade("Sell signal rejected: EMA not aligned", df)

            sig = StrategySignal(
                direction="SELL",
                strategy_name=self.name,
                timeframe=self.timeframes[0],
                entry_price=round(close, 2),
                stop_loss=round(sl, 2),
                take_profit_1=round(tp1, 2),
                take_profit_2=round(tp2, 2),
                raw_confidence=min(sell_confidence, 100),
                reasoning=(
                    f"Bearish trend confirmed: EMA8<{ema8:.1f} < EMA21<{ema21:.1f} < EMA50<{ema50:.1f}. "
                    f"ADX={adx:.1f}. RSI={rsi:.1f}. HTF bias: {htf_bias}. Session: {session}."
                ),
                conditions_met=[c for c in conditions_failed if "bear" in c.lower() or "sell" in c.lower()],
                atr=atr, rsi=rsi, adx=adx,
                macd_signal=last["macd_signal"],
                ema_aligned=ema_bear_aligned,
                session=session,
                market_regime=regime,
                htf_bias=htf_bias,
            )
            sig.risk_reward_ratio = sig.compute_rr()
            return sig

        return self._no_trade(
            f"No clear trend signal. BUY_score={buy_confidence}, SELL_score={sell_confidence}, "
            f"ADX={adx:.1f}, RSI={rsi:.1f}",
            df,
        )

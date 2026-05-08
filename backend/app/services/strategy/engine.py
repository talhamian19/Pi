"""
StrategyEngine: orchestrates all strategies, applies ML scoring,
enforces risk rules, and produces the final signal.
"""
from typing import List, Optional, Dict
import pandas as pd
from datetime import datetime, timedelta
from loguru import logger

from app.services.strategy.base import BaseStrategy, StrategySignal
from app.services.strategy.trend_following import TrendFollowingStrategy
from app.services.strategy.mean_reversion import MeanReversionStrategy
from app.services.strategy.smart_money import SmartMoneyStrategy
from app.services.strategy.volatility import VolatilityStrategy
from app.services.strategy.momentum import MomentumStrategy
from app.core.config import settings


class StrategyEngine:
    """
    Multi-strategy ensemble engine with ML scoring overlay.

    Architecture:
    1. Each strategy runs independently on candle data
    2. Only signals with RR >= MIN_RR and raw_confidence >= 40 pass the gate
    3. ML scorer re-ranks signals (loaded separately)
    4. Risk manager validates position sizing and daily limits
    5. Top signal is returned for execution
    """

    def __init__(self):
        self.strategies: List[BaseStrategy] = [
            TrendFollowingStrategy(),
            MeanReversionStrategy(),
            SmartMoneyStrategy(),
            VolatilityStrategy(),
            MomentumStrategy(),
        ]
        self._ml_scorer = None  # injected after ML module loads
        self._last_signals: List[StrategySignal] = []
        self._signal_history: List[Dict] = []

    def inject_ml_scorer(self, scorer):
        """Inject the ML scorer after initialization (avoid circular imports)."""
        self._ml_scorer = scorer

    async def run_all(
        self,
        candle_data: Dict[str, pd.DataFrame],
        htf_data: Optional[Dict[str, pd.DataFrame]] = None,
    ) -> List[StrategySignal]:
        """
        Run all strategies and return filtered, ranked signals.

        Args:
            candle_data: dict of timeframe -> DataFrame
            htf_data: optional higher timeframe DataFrames
        """
        raw_signals = []

        for strategy in self.strategies:
            try:
                for tf in strategy.timeframes:
                    if tf not in candle_data:
                        continue
                    df = candle_data[tf]
                    if df is None or df.empty or len(df) < 30:
                        continue

                    # Get HTF context
                    htf_df = None
                    if htf_data:
                        htf_tf = self._get_htf(tf)
                        htf_df = htf_data.get(htf_tf)

                    signal = strategy.analyze(df, htf_df)

                    if signal.direction != "NO_TRADE":
                        signal.risk_reward_ratio = signal.compute_rr()
                        raw_signals.append(signal)
                        logger.info(
                            f"Strategy {strategy.name} [{tf}]: "
                            f"{signal.direction} @ {signal.entry_price:.2f} "
                            f"RR={signal.risk_reward_ratio:.2f} "
                            f"conf={signal.raw_confidence:.0f}"
                        )

            except Exception as e:
                logger.error(f"Strategy {strategy.name} error: {e}", exc_info=True)

        # Gate 1: minimum RR and confidence
        filtered = [
            s for s in raw_signals
            if s.risk_reward_ratio >= settings.MIN_RR_RATIO and s.raw_confidence >= 40
        ]

        if not filtered:
            logger.debug("No signals passed the quality gate")
            return []

        # Gate 2: ML scoring
        if self._ml_scorer:
            try:
                filtered = self._ml_scorer.score_and_rank(filtered)
            except Exception as e:
                logger.warning(f"ML scorer error (using rule scores): {e}")
                filtered.sort(key=lambda s: s.raw_confidence, reverse=True)
        else:
            filtered.sort(key=lambda s: s.raw_confidence, reverse=True)

        # Gate 3: deduplicate — don't emit conflicting directions from same timeframe
        filtered = self._deduplicate_signals(filtered)

        self._last_signals = filtered
        return filtered

    def _deduplicate_signals(self, signals: List[StrategySignal]) -> List[StrategySignal]:
        """Remove conflicting signals on same timeframe. Keep highest confidence."""
        tf_best: Dict[str, StrategySignal] = {}
        for signal in signals:
            key = signal.timeframe
            if key not in tf_best:
                tf_best[key] = signal
            else:
                existing = tf_best[key]
                if existing.direction != signal.direction:
                    # Conflicting directions — keep the one with higher confidence
                    if signal.raw_confidence > existing.raw_confidence:
                        tf_best[key] = signal
                    # If same direction but different strategy, merge confidence
                elif signal.raw_confidence > existing.raw_confidence:
                    tf_best[key] = signal

        return list(tf_best.values())

    def _get_htf(self, tf: str) -> str:
        """Return the next higher timeframe."""
        hierarchy = ["M1", "M5", "M15", "H1", "H4", "D1"]
        try:
            idx = hierarchy.index(tf)
            return hierarchy[min(idx + 2, len(hierarchy) - 1)]
        except ValueError:
            return "H4"

    def get_market_regime_summary(self, df: pd.DataFrame) -> Dict:
        """Quick market regime analysis from any strategy."""
        strategy = self.strategies[0]
        df_with_indicators = strategy.compute_indicators(df)
        last = df_with_indicators.iloc[-1]
        regime = strategy.identify_regime(df_with_indicators)
        session = strategy.get_session()

        return {
            "regime": regime,
            "session": session,
            "atr": round(last.get("atr", 0), 2),
            "adx": round(last.get("adx", 0), 1),
            "rsi": round(last.get("rsi", 50), 1),
            "ema_trend": "bullish" if last.get("ema21", 0) > last.get("ema50", 0) else "bearish",
            "bb_pct": round(last.get("bb_pct", 0.5), 2),
            "timestamp": datetime.utcnow().isoformat(),
        }


# Global singleton
strategy_engine = StrategyEngine()

"""
Feature Engineering for ML signal scoring.

Features are designed to be:
1. Causal — no look-ahead bias
2. Normalized/scaled appropriately
3. Explainable — no black-box feature blends
"""
import numpy as np
import pandas as pd
from typing import Dict, List, Any
from app.services.strategy.base import StrategySignal


SESSION_MAP = {"asian": 0, "london": 1, "new_york": 2, "overlap_close": 3, "off_hours": 4}
REGIME_MAP = {
    "trending_up": 0, "trending_down": 1, "ranging": 2,
    "transitioning": 3, "volatile": 4, "unknown": 5,
}
DIRECTION_MAP = {"BUY": 1, "SELL": -1, "NO_TRADE": 0}
STRATEGY_MAP = {
    "trend_following": 0, "mean_reversion": 1, "smart_money": 2,
    "volatility_breakout": 3, "momentum": 4,
}


class FeatureEngineer:
    """Extracts a fixed-length feature vector from a StrategySignal."""

    FEATURE_NAMES: List[str] = [
        "direction",
        "strategy_id",
        "raw_confidence",
        "risk_reward_ratio",
        "atr",
        "rsi",
        "rsi_normalized",       # (rsi - 50) / 50 [-1, 1]
        "adx",
        "adx_normalized",
        "macd_sign",            # sign of macd signal
        "bb_position",
        "ema_aligned",
        "session_id",
        "regime_id",
        "pip_risk_atr_ratio",   # pip_risk / atr
        "rr_bonus",             # rr - 1.5 (excess above minimum)
        "confidence_x_rr",     # interaction feature
        "is_trend_session",     # london or ny = 1
        "is_volatile_regime",
        "is_trending_regime",
    ]

    def signal_to_features(self, signal: StrategySignal) -> np.ndarray:
        """Convert a StrategySignal to a numpy feature vector."""
        atr = max(signal.atr, 0.01)
        pip_risk = abs(signal.entry_price - signal.stop_loss)
        rr = signal.risk_reward_ratio

        direction = DIRECTION_MAP.get(signal.direction, 0)
        strategy_id = STRATEGY_MAP.get(signal.strategy_name, 5)
        session_id = SESSION_MAP.get(signal.session, 4)
        regime_id = REGIME_MAP.get(signal.market_regime, 5)

        rsi = signal.rsi if signal.rsi else 50.0
        rsi_norm = (rsi - 50.0) / 50.0
        adx = signal.adx if signal.adx else 20.0
        adx_norm = min(adx / 100.0, 1.0)
        macd_sign = np.sign(signal.macd_signal) if signal.macd_signal else 0.0
        bb_pos = signal.bb_position if signal.bb_position is not None else 0.5
        ema_aligned = 1.0 if signal.ema_aligned else 0.0
        is_trend_session = 1.0 if signal.session in ["london", "new_york"] else 0.0
        is_volatile = 1.0 if "volatile" in signal.market_regime else 0.0
        is_trending = 1.0 if "trending" in signal.market_regime else 0.0

        features = np.array([
            direction,
            strategy_id,
            signal.raw_confidence / 100.0,
            rr,
            atr,
            rsi,
            rsi_norm,
            adx,
            adx_norm,
            macd_sign,
            bb_pos,
            ema_aligned,
            session_id,
            regime_id,
            pip_risk / atr,
            max(rr - 1.5, 0),
            (signal.raw_confidence / 100.0) * rr,
            is_trend_session,
            is_volatile,
            is_trending,
        ], dtype=np.float32)

        return features

    def signals_to_matrix(self, signals: List[StrategySignal]) -> np.ndarray:
        return np.vstack([self.signal_to_features(s) for s in signals])

    def historical_to_training_features(self, signal_records: List[Dict]) -> pd.DataFrame:
        """Convert stored signal records to a training DataFrame."""
        rows = []
        for rec in signal_records:
            row = {
                "direction": DIRECTION_MAP.get(rec.get("direction", "NO_TRADE"), 0),
                "strategy_id": STRATEGY_MAP.get(rec.get("strategy_name", ""), 5),
                "raw_confidence": rec.get("confidence_score", 50) / 100.0,
                "risk_reward_ratio": rec.get("risk_reward_ratio", 1.5),
                "atr": rec.get("atr_at_signal", 5.0),
                "rsi": rec.get("rsi_value", 50.0),
                "rsi_normalized": (rec.get("rsi_value", 50.0) - 50.0) / 50.0,
                "adx": rec.get("adx_value", 20.0),
                "adx_normalized": min(rec.get("adx_value", 20.0) / 100.0, 1.0),
                "macd_sign": np.sign(rec.get("macd_signal", 0)),
                "bb_position": rec.get("bb_position", 0.5),
                "ema_aligned": 1.0 if rec.get("ema_alignment") else 0.0,
                "session_id": SESSION_MAP.get(rec.get("session", ""), 4),
                "regime_id": REGIME_MAP.get(rec.get("market_regime", ""), 5),
                "is_trend_session": 1.0 if rec.get("session") in ["london", "new_york"] else 0.0,
                "is_volatile_regime": 1.0 if "volatile" in str(rec.get("market_regime", "")) else 0.0,
                "is_trending_regime": 1.0 if "trending" in str(rec.get("market_regime", "")) else 0.0,
                # Target
                "outcome": 1.0 if rec.get("outcome") == "win" else 0.0,
            }
            rows.append(row)

        return pd.DataFrame(rows)

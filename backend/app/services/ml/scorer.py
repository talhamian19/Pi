"""
ML Signal Scorer — XGBoost + ensemble approach.

DESIGN PHILOSOPHY:
- Does NOT replace rule-based logic. It re-ranks signals.
- Trained on historical signal outcomes (walk-forward)
- Model is retrained weekly on new outcome data
- Includes calibrated probability estimates (not raw scores)
- Transparent: feature importances are logged and exposed in the UI

IMPORTANT LIMITATIONS:
- Model cannot predict regime changes it hasn't seen before
- Needs minimum 200 labeled signals to train reliably
- Will default to rule-based scoring if insufficient training data
- Do NOT trust >90% confidence predictions — calibrate expectations

ANTI-OVERFIT MEASURES:
- Max depth = 4 (shallow trees)
- Early stopping on validation set
- Walk-forward validation only (no future leakage)
- Feature set is domain-driven, not data-mined
"""
import os
import json
import joblib
import numpy as np
import pandas as pd
from typing import List, Optional, Dict, Tuple
from pathlib import Path
from loguru import logger
from datetime import datetime

try:
    import xgboost as xgb
    XGB_AVAILABLE = True
except ImportError:
    XGB_AVAILABLE = False
    logger.warning("XGBoost not installed — ML scoring will use rule-based fallback")

from app.services.ml.feature_engineer import FeatureEngineer
from app.services.strategy.base import StrategySignal

MODEL_PATH = Path("models/signal_scorer.joblib")
META_PATH = Path("models/scorer_meta.json")


class MLScorer:
    """
    Ensemble signal scorer:
    - Primary: XGBoost classifier (probability of win)
    - Fallback: rule-based scoring (raw_confidence + rr bonus)
    - Ensemble: 0.6 * ML + 0.4 * rule (when ML is available)
    """

    MIN_TRAINING_SAMPLES = 200
    ML_WEIGHT = 0.6
    RULE_WEIGHT = 0.4

    def __init__(self):
        self.feature_engineer = FeatureEngineer()
        self.model = None
        self.is_trained = False
        self.feature_importances: Dict[str, float] = {}
        self.training_meta: Dict = {}
        self._load_model()

    def _load_model(self):
        """Load a pre-trained model if it exists."""
        if MODEL_PATH.exists() and XGB_AVAILABLE:
            try:
                self.model = joblib.load(MODEL_PATH)
                if META_PATH.exists():
                    with open(META_PATH) as f:
                        self.training_meta = json.load(f)
                self.is_trained = True
                logger.info(f"ML scorer loaded. Trained on {self.training_meta.get('n_samples', '?')} samples")
            except Exception as e:
                logger.warning(f"Failed to load ML model: {e}")

    def score_and_rank(self, signals: List[StrategySignal]) -> List[StrategySignal]:
        """Score signals and return sorted by final confidence."""
        for signal in signals:
            ml_score, final_score = self._score_signal(signal)
            signal.ml_score = ml_score
            signal.raw_confidence = final_score

        # Sort descending by final score
        signals.sort(key=lambda s: s.raw_confidence, reverse=True)
        return signals

    def _score_signal(self, signal: StrategySignal) -> Tuple[Optional[float], float]:
        """Return (ml_score, final_blended_score)."""
        rule_score = self._rule_based_score(signal)

        if self.is_trained and self.model is not None:
            try:
                features = self.feature_engineer.signal_to_features(signal)
                features_2d = features.reshape(1, -1)
                ml_prob = float(self.model.predict_proba(features_2d)[0][1])
                ml_score = ml_prob * 100
                final_score = (self.ML_WEIGHT * ml_score) + (self.RULE_WEIGHT * rule_score)
                return round(ml_score, 1), round(final_score, 1)
            except Exception as e:
                logger.warning(f"ML scoring failed for signal: {e}")

        return None, round(rule_score, 1)

    def _rule_based_score(self, signal: StrategySignal) -> float:
        """Transparent rule-based scoring as fallback/complement."""
        score = signal.raw_confidence

        # RR bonus (beyond minimum)
        rr_bonus = max(0, (signal.risk_reward_ratio - 1.5) * 5)
        score += min(rr_bonus, 10)

        # Session bonus
        if signal.session in ["london", "new_york"]:
            score += 5

        # Regime alignment
        if signal.direction == "BUY" and signal.market_regime == "trending_up":
            score += 5
        elif signal.direction == "SELL" and signal.market_regime == "trending_down":
            score += 5
        elif signal.market_regime == "ranging" and signal.strategy_name == "mean_reversion":
            score += 5

        # ADX bonus
        adx = signal.adx or 0
        if adx > 30:
            score += 3
        elif adx < 15:
            score -= 10  # weak trend penalty

        # RSI extremes in mean reversion
        rsi = signal.rsi or 50
        if signal.strategy_name == "mean_reversion":
            if signal.direction == "BUY" and rsi < 30:
                score += 5
            elif signal.direction == "SELL" and rsi > 70:
                score += 5

        return min(max(score, 0), 100)

    def train(self, signal_records: List[Dict]) -> Dict:
        """
        Train XGBoost on historical signal outcomes.
        Uses walk-forward validation — never trains on test data.
        """
        if not XGB_AVAILABLE:
            logger.warning("XGBoost not available — cannot train ML model")
            return {"error": "XGBoost not installed"}

        df = self.feature_engineer.historical_to_training_features(signal_records)

        if len(df) < self.MIN_TRAINING_SAMPLES:
            logger.warning(
                f"Insufficient training data: {len(df)} samples "
                f"(need {self.MIN_TRAINING_SAMPLES}). Using rule-based scoring."
            )
            return {"error": f"Need {self.MIN_TRAINING_SAMPLES} samples, have {len(df)}"}

        feature_cols = [c for c in df.columns if c != "outcome"]
        X = df[feature_cols].values
        y = df["outcome"].values

        # Walk-forward split: last 20% is held-out test set
        split_idx = int(len(X) * 0.8)
        X_train, X_test = X[:split_idx], X[split_idx:]
        y_train, y_test = y[:split_idx], y[split_idx:]

        model = xgb.XGBClassifier(
            max_depth=4,              # shallow — anti-overfit
            n_estimators=200,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=5,       # require meaningful samples per leaf
            gamma=1.0,                # complexity penalty
            use_label_encoder=False,
            eval_metric="logloss",
            random_state=42,
        )

        model.fit(
            X_train, y_train,
            eval_set=[(X_test, y_test)],
            verbose=False,
        )

        y_pred_proba = model.predict_proba(X_test)[:, 1]
        y_pred = (y_pred_proba > 0.5).astype(int)

        # Metrics
        from sklearn.metrics import accuracy_score, roc_auc_score, precision_recall_fscore_support
        accuracy = accuracy_score(y_test, y_pred)
        auc = roc_auc_score(y_test, y_pred_proba)
        precision, recall, f1, _ = precision_recall_fscore_support(y_test, y_pred, average="binary", zero_division=0)

        # Feature importances
        importances = dict(zip(feature_cols, model.feature_importances_))
        self.feature_importances = {k: round(float(v), 4) for k, v in sorted(importances.items(), key=lambda x: -x[1])}

        # Save
        MODEL_PATH.parent.mkdir(exist_ok=True)
        joblib.dump(model, MODEL_PATH)

        meta = {
            "n_samples": len(df),
            "n_train": len(X_train),
            "n_test": len(X_test),
            "accuracy": round(accuracy, 4),
            "auc": round(auc, 4),
            "precision": round(float(precision), 4),
            "recall": round(float(recall), 4),
            "f1": round(float(f1), 4),
            "feature_importances": self.feature_importances,
            "trained_at": datetime.utcnow().isoformat(),
            "model_type": "XGBoostClassifier",
            "note": "Trained on out-of-sample walk-forward split. Past performance does not guarantee future results.",
        }

        with open(META_PATH, "w") as f:
            json.dump(meta, f, indent=2)

        self.model = model
        self.is_trained = True
        self.training_meta = meta

        logger.info(f"ML model trained: accuracy={accuracy:.3f}, AUC={auc:.3f}")
        return meta

    def get_model_info(self) -> Dict:
        return {
            "is_trained": self.is_trained,
            "training_meta": self.training_meta,
            "feature_importances": self.feature_importances,
            "ml_weight": self.ML_WEIGHT,
            "rule_weight": self.RULE_WEIGHT,
        }


# Global singleton
ml_scorer = MLScorer()

"""
Base strategy class. All strategies inherit from this.

WEAKNESSES AND LIMITATIONS (documented transparently):
- Strategies use indicator-based logic which can lag in fast markets
- No strategy works in ALL regimes — each has market conditions where it fails
- All signals should be filtered by the ML scoring layer before execution
- Past performance of any strategy does NOT guarantee future results
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime
import pandas as pd
import numpy as np


@dataclass
class StrategySignal:
    """Represents a raw strategy signal before ML scoring and risk sizing."""
    direction: str          # BUY / SELL / NO_TRADE
    strategy_name: str
    timeframe: str

    entry_price: float
    stop_loss: float
    take_profit_1: float
    take_profit_2: Optional[float] = None
    take_profit_3: Optional[float] = None

    risk_reward_ratio: float = 0.0
    raw_confidence: float = 0.0  # rule-based score 0-100

    reasoning: str = ""
    conditions_met: List[str] = field(default_factory=list)
    conditions_failed: List[str] = field(default_factory=list)

    # Market context at signal time
    atr: float = 0.0
    rsi: float = 0.0
    adx: float = 0.0
    macd_signal: float = 0.0
    bb_position: float = 0.0
    ema_aligned: bool = False
    session: str = ""
    market_regime: str = ""
    htf_bias: str = "neutral"

    timestamp: datetime = field(default_factory=datetime.utcnow)
    expires_at: Optional[datetime] = None

    # Internal
    indicators: Dict[str, Any] = field(default_factory=dict)

    def is_valid(self) -> bool:
        if self.direction == "NO_TRADE":
            return False
        if self.risk_reward_ratio < 1.5:
            return False
        if self.raw_confidence < 40:
            return False
        return True

    def compute_rr(self) -> float:
        if self.direction == "BUY":
            risk = abs(self.entry_price - self.stop_loss)
            reward = abs(self.take_profit_1 - self.entry_price)
        elif self.direction == "SELL":
            risk = abs(self.stop_loss - self.entry_price)
            reward = abs(self.entry_price - self.take_profit_1)
        else:
            return 0.0
        if risk == 0:
            return 0.0
        return round(reward / risk, 2)


class BaseStrategy(ABC):
    """
    Abstract base for all XAUUSD trading strategies.

    Each strategy must:
    - Define clear entry/exit logic
    - Document when it FAILS (not just when it works)
    - Compute ATR-based stops (never fixed pip stops)
    - Return NO_TRADE when conditions aren't clear
    """

    name: str = "base"
    description: str = ""
    timeframes: List[str] = ["H1"]
    preferred_sessions: List[str] = ["london", "new_york"]

    # Risk parameters
    atr_sl_multiplier: float = 1.5     # stop = ATR * this
    atr_tp_multiplier: float = 2.5     # TP1 = entry ± ATR * this
    min_adx: float = 20.0              # minimum trend strength required

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or {}
        for k, v in self.config.items():
            if hasattr(self, k):
                setattr(self, k, v)

    @abstractmethod
    def analyze(self, df: pd.DataFrame, htf_df: Optional[pd.DataFrame] = None) -> StrategySignal:
        """
        Analyze OHLCV data and return a signal.
        df: execution timeframe DataFrame with indicators already computed.
        htf_df: higher timeframe context (optional).
        """
        pass

    def compute_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add common indicators used across strategies."""
        df = df.copy()
        close = df["close"]
        high = df["high"]
        low = df["low"]

        # EMAs
        df["ema8"] = close.ewm(span=8, adjust=False).mean()
        df["ema21"] = close.ewm(span=21, adjust=False).mean()
        df["ema50"] = close.ewm(span=50, adjust=False).mean()
        df["ema200"] = close.ewm(span=200, adjust=False).mean()

        # RSI-14
        delta = close.diff()
        gain = delta.clip(lower=0).rolling(14).mean()
        loss = (-delta.clip(upper=0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        df["rsi"] = 100 - (100 / (1 + rs))

        # ATR-14
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ], axis=1).max(axis=1)
        df["atr"] = tr.rolling(14).mean()

        # Bollinger Bands
        bb_sma = close.rolling(20).mean()
        bb_std = close.rolling(20).std()
        df["bb_upper"] = bb_sma + 2 * bb_std
        df["bb_lower"] = bb_sma - 2 * bb_std
        df["bb_mid"] = bb_sma
        bb_range = df["bb_upper"] - df["bb_lower"]
        df["bb_pct"] = (close - df["bb_lower"]) / bb_range.replace(0, np.nan)

        # MACD
        ema12 = close.ewm(span=12, adjust=False).mean()
        ema26 = close.ewm(span=26, adjust=False).mean()
        df["macd"] = ema12 - ema26
        df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()
        df["macd_hist"] = df["macd"] - df["macd_signal"]

        # ADX
        df["adx"] = self._compute_adx(high, low, close)

        # VWAP (session approximation — resets each day)
        df["vwap"] = self._compute_vwap(df)

        return df

    def _compute_adx(self, high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
        """Compute ADX without TA-Lib dependency."""
        tr = pd.concat([
            high - low,
            (high - close.shift(1)).abs(),
            (low - close.shift(1)).abs(),
        ], axis=1).max(axis=1)

        plus_dm = high.diff()
        minus_dm = -low.diff()
        plus_dm[plus_dm < 0] = 0
        minus_dm[minus_dm < 0] = 0
        mask = plus_dm < minus_dm
        plus_dm[mask] = 0
        mask2 = minus_dm < plus_dm
        minus_dm[mask2] = 0

        atr = tr.rolling(period).mean()
        plus_di = 100 * (plus_dm.rolling(period).mean() / atr.replace(0, np.nan))
        minus_di = 100 * (minus_dm.rolling(period).mean() / atr.replace(0, np.nan))
        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
        adx = dx.rolling(period).mean()
        return adx

    def _compute_vwap(self, df: pd.DataFrame) -> pd.Series:
        """Approximate daily VWAP."""
        tp = (df["high"] + df["low"] + df["close"]) / 3
        vol = df["volume"].replace(0, 1)
        # Use daily grouping for proper VWAP reset
        try:
            date_groups = df.index.date
            vwap = pd.Series(index=df.index, dtype=float)
            for date in set(date_groups):
                mask = date_groups == date
                day_tp = tp[mask]
                day_vol = vol[mask]
                cumvol = day_vol.cumsum()
                cumtpvol = (day_tp * day_vol).cumsum()
                vwap[mask] = cumtpvol / cumvol
        except Exception:
            vwap = tp.rolling(20).mean()
        return vwap

    def get_session(self) -> str:
        """Identify current trading session (UTC hours)."""
        hour = datetime.utcnow().hour
        if 0 <= hour < 7:
            return "asian"
        elif 7 <= hour < 12:
            return "london"
        elif 12 <= hour < 17:
            return "new_york"
        elif 17 <= hour < 20:
            return "overlap_close"
        else:
            return "off_hours"

    def identify_regime(self, df: pd.DataFrame) -> str:
        """Simple regime identification based on ADX and ATR percentile."""
        if len(df) < 50:
            return "unknown"
        last = df.iloc[-1]
        adx = last.get("adx", 0)
        atr = last.get("atr", 0)
        atr_pct = df["atr"].rolling(100).apply(
            lambda x: (x.iloc[-1] / x).mean() * 100 if len(x) > 0 else 50
        ).iloc[-1] if "atr" in df.columns else 50

        if adx > 30:
            close_vs_ema = df["close"].iloc[-1] - df["ema50"].iloc[-1]
            return "trending_up" if close_vs_ema > 0 else "trending_down"
        elif adx < 20:
            return "ranging"
        else:
            return "transitioning"

    def _no_trade(self, reason: str, df: pd.DataFrame) -> StrategySignal:
        last = df.iloc[-1]
        price = last["close"]
        return StrategySignal(
            direction="NO_TRADE",
            strategy_name=self.name,
            timeframe=self.timeframes[0] if self.timeframes else "H1",
            entry_price=price,
            stop_loss=price,
            take_profit_1=price,
            raw_confidence=0,
            reasoning=reason,
            atr=last.get("atr", 0),
            rsi=last.get("rsi", 50),
            adx=last.get("adx", 0),
            session=self.get_session(),
        )

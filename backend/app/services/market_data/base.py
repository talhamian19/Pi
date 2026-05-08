from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
import pandas as pd


@dataclass
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    timeframe: str = "H1"

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "timeframe": self.timeframe,
        }


@dataclass
class Tick:
    timestamp: datetime
    bid: float
    ask: float
    symbol: str = "XAU/USD"

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2

    @property
    def spread(self) -> float:
        return self.ask - self.bid


class BaseDataProvider(ABC):
    name: str = "base"

    @abstractmethod
    async def fetch_candles(
        self,
        symbol: str,
        timeframe: str,
        count: int = 500,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> List[Candle]:
        pass

    @abstractmethod
    async def get_latest_tick(self, symbol: str) -> Optional[Tick]:
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        pass

    def candles_to_df(self, candles: List[Candle]) -> pd.DataFrame:
        if not candles:
            return pd.DataFrame()
        data = [c.to_dict() for c in candles]
        df = pd.DataFrame(data)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp").sort_index()
        return df

    @staticmethod
    def tf_to_granularity(tf: str) -> str:
        mapping = {
            "M1": "M1", "M5": "M5", "M15": "M15",
            "H1": "H1", "H4": "H4", "D1": "D",
        }
        return mapping.get(tf, "H1")

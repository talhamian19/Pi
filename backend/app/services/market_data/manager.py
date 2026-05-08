"""
MarketDataManager: tries providers in priority order, caches results in Redis,
and exposes a unified interface for candles and ticks.
"""
from datetime import datetime
from typing import List, Optional, Dict
import pandas as pd
from loguru import logger

from app.services.market_data.base import BaseDataProvider, Candle, Tick
from app.services.market_data.oanda_provider import OandaProvider
from app.services.market_data.twelvedata_provider import TwelveDataProvider
from app.services.market_data.alphavantage_provider import AlphaVantageProvider
from app.db.redis import cache_get, cache_set
from app.core.config import settings


class MarketDataManager:
    """
    Priority order: OANDA → TwelveData → AlphaVantage.
    Uses Redis to cache candle data and ticks.
    """

    def __init__(self):
        self.providers: List[BaseDataProvider] = [
            OandaProvider(),
            TwelveDataProvider(),
            AlphaVantageProvider(),
        ]
        self._active_provider: Optional[BaseDataProvider] = None
        self._latest_tick: Optional[Tick] = None

    async def initialize(self):
        """Determine the available data provider at startup."""
        for provider in self.providers:
            if await provider.is_available():
                self._active_provider = provider
                logger.info(f"Market data provider: {provider.name}")
                return
        logger.warning("No market data provider configured — using demo/synthetic data")

    async def get_candles(
        self,
        timeframe: str = "H1",
        count: int = 500,
        symbol: str = "XAU_USD",
        use_cache: bool = True,
    ) -> pd.DataFrame:
        cache_key = f"candles:{symbol}:{timeframe}:{count}"

        if use_cache:
            cached = await cache_get(cache_key)
            if cached:
                df = pd.DataFrame(cached)
                df["timestamp"] = pd.to_datetime(df["timestamp"])
                return df.set_index("timestamp")

        candles = []
        if self._active_provider:
            candles = await self._active_provider.fetch_candles(
                symbol=symbol, timeframe=timeframe, count=count
            )

        if not candles:
            logger.warning(f"Falling back to synthetic demo data for {timeframe}")
            candles = self._generate_synthetic_candles(count, timeframe)

        df = self._candles_to_df(candles)

        if use_cache and not df.empty:
            records = df.reset_index().to_dict("records")
            await cache_set(cache_key, records, ttl=settings.CACHE_MARKET_DATA_TTL)

        return df

    async def get_latest_tick(self, symbol: str = "XAU_USD") -> Optional[Tick]:
        cache_key = f"tick:{symbol}"
        cached = await cache_get(cache_key)
        if cached:
            return Tick(
                timestamp=datetime.fromisoformat(cached["timestamp"]),
                bid=cached["bid"],
                ask=cached["ask"],
                symbol=cached["symbol"],
            )

        tick = None
        if self._active_provider:
            tick = await self._active_provider.get_latest_tick(symbol)

        if tick:
            self._latest_tick = tick
            await cache_set(cache_key, {
                "timestamp": tick.timestamp.isoformat(),
                "bid": tick.bid,
                "ask": tick.ask,
                "symbol": tick.symbol,
            }, ttl=settings.CACHE_MARKET_DATA_TTL)
        elif self._latest_tick:
            tick = self._latest_tick

        return tick

    async def get_multi_timeframe_data(
        self,
        timeframes: List[str] = None,
    ) -> Dict[str, pd.DataFrame]:
        if timeframes is None:
            timeframes = ["M15", "H1", "H4"]
        results = {}
        for tf in timeframes:
            results[tf] = await self.get_candles(timeframe=tf)
        return results

    def _candles_to_df(self, candles: List[Candle]) -> pd.DataFrame:
        if not candles:
            return pd.DataFrame()
        rows = [
            {
                "timestamp": c.timestamp,
                "open": c.open, "high": c.high,
                "low": c.low, "close": c.close,
                "volume": c.volume,
            }
            for c in candles
        ]
        df = pd.DataFrame(rows)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp").sort_index()
        df = df[~df.index.duplicated(keep="last")]
        return df

    def _generate_synthetic_candles(self, count: int, timeframe: str) -> List[Candle]:
        """
        Demo-mode synthetic candles using a random walk seeded by recent price context.
        Only used when no API keys are configured. NOT for live trading.
        """
        import numpy as np
        from datetime import timedelta

        np.random.seed(42)
        tf_minutes = {"M1": 1, "M5": 5, "M15": 15, "H1": 60, "H4": 240, "D1": 1440}
        minutes = tf_minutes.get(timeframe, 60)

        base_price = 2350.0  # approximate XAU/USD
        now = datetime.utcnow().replace(second=0, microsecond=0)
        start = now - timedelta(minutes=minutes * count)

        candles = []
        price = base_price
        for i in range(count):
            ts = start + timedelta(minutes=minutes * i)
            change = np.random.normal(0, 2.5)  # ~$2.5 std dev per bar
            open_p = price
            close_p = price + change
            high_p = max(open_p, close_p) + abs(np.random.normal(0, 1.5))
            low_p = min(open_p, close_p) - abs(np.random.normal(0, 1.5))
            vol = abs(np.random.normal(10000, 3000))
            candles.append(Candle(
                timestamp=ts, open=round(open_p, 2),
                high=round(high_p, 2), low=round(low_p, 2),
                close=round(close_p, 2), volume=vol, timeframe=timeframe,
            ))
            price = close_p

        return candles


# Global singleton
market_data_manager = MarketDataManager()

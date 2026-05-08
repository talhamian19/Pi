"""
TwelveData REST API provider — free tier supports XAU/USD.
"""
import aiohttp
from datetime import datetime
from typing import List, Optional
from loguru import logger

from app.services.market_data.base import BaseDataProvider, Candle, Tick
from app.core.config import settings


TWELVEDATA_BASE_URL = "https://api.twelvedata.com"

TIMEFRAME_MAP = {
    "M1": "1min", "M5": "5min", "M15": "15min",
    "H1": "1h", "H4": "4h", "D1": "1day",
}


class TwelveDataProvider(BaseDataProvider):
    name = "twelvedata"

    def __init__(self):
        self.api_key = settings.TWELVEDATA_API_KEY

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def fetch_candles(
        self,
        symbol: str = "XAU/USD",
        timeframe: str = "H1",
        count: int = 500,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> List[Candle]:
        interval = TIMEFRAME_MAP.get(timeframe, "1h")
        params = {
            "symbol": symbol,
            "interval": interval,
            "outputsize": min(count, 5000),
            "apikey": self.api_key,
            "format": "JSON",
        }
        if start:
            params["start_date"] = start.strftime("%Y-%m-%d %H:%M:%S")
        if end:
            params["end_date"] = end.strftime("%Y-%m-%d %H:%M:%S")

        url = f"{TWELVEDATA_BASE_URL}/time_series"
        candles = []

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status != 200:
                        logger.warning(f"TwelveData error: {resp.status}")
                        return []
                    data = await resp.json()

            if data.get("status") == "error":
                logger.warning(f"TwelveData API error: {data.get('message')}")
                return []

            for bar in reversed(data.get("values", [])):
                ts = datetime.strptime(bar["datetime"], "%Y-%m-%d %H:%M:%S")
                candles.append(Candle(
                    timestamp=ts,
                    open=float(bar["open"]),
                    high=float(bar["high"]),
                    low=float(bar["low"]),
                    close=float(bar["close"]),
                    volume=float(bar.get("volume", 0)),
                    timeframe=timeframe,
                ))
        except Exception as e:
            logger.error(f"TwelveData fetch_candles error: {e}")

        return candles

    async def get_latest_tick(self, symbol: str = "XAU/USD") -> Optional[Tick]:
        url = f"{TWELVEDATA_BASE_URL}/price"
        params = {"symbol": symbol, "apikey": self.api_key}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()
            price = float(data.get("price", 0))
            if price == 0:
                return None
            return Tick(timestamp=datetime.utcnow(), bid=price - 0.15, ask=price + 0.15, symbol=symbol)
        except Exception as e:
            logger.error(f"TwelveData tick error: {e}")
            return None

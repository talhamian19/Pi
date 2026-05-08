"""
AlphaVantage provider for XAUUSD. Free tier: 25 req/day. Use as fallback.
"""
import aiohttp
from datetime import datetime
from typing import List, Optional
from loguru import logger

from app.services.market_data.base import BaseDataProvider, Candle, Tick
from app.core.config import settings


AV_BASE_URL = "https://www.alphavantage.co/query"


class AlphaVantageProvider(BaseDataProvider):
    name = "alphavantage"

    def __init__(self):
        self.api_key = settings.ALPHAVANTAGE_API_KEY

    async def is_available(self) -> bool:
        return bool(self.api_key)

    async def fetch_candles(
        self,
        symbol: str = "XAUUSD",
        timeframe: str = "H1",
        count: int = 500,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> List[Candle]:
        # AV uses FX functions for gold
        function_map = {
            "M1": ("FX_INTRADAY", "1min"),
            "M5": ("FX_INTRADAY", "5min"),
            "M15": ("FX_INTRADAY", "15min"),
            "H1": ("FX_INTRADAY", "60min"),
            "H4": ("FX_INTRADAY", "60min"),  # need to resample
            "D1": ("FX_DAILY", None),
        }

        func_name, interval = function_map.get(timeframe, ("FX_INTRADAY", "60min"))
        params = {
            "function": func_name,
            "from_symbol": "XAU",
            "to_symbol": "USD",
            "apikey": self.api_key,
            "outputsize": "full" if count > 100 else "compact",
        }
        if interval:
            params["interval"] = interval

        candles = []
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(AV_BASE_URL, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()

            # Parse the time series key
            ts_key = next((k for k in data if "Time Series" in k), None)
            if not ts_key:
                logger.warning(f"AlphaVantage: no time series key in response: {list(data.keys())}")
                return []

            ts = data[ts_key]
            for dt_str, ohlc in sorted(ts.items())[-count:]:
                try:
                    ts_dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    ts_dt = datetime.strptime(dt_str, "%Y-%m-%d")
                candles.append(Candle(
                    timestamp=ts_dt,
                    open=float(ohlc.get("1. open", 0)),
                    high=float(ohlc.get("2. high", 0)),
                    low=float(ohlc.get("3. low", 0)),
                    close=float(ohlc.get("4. close", 0)),
                    volume=0.0,
                    timeframe=timeframe,
                ))
        except Exception as e:
            logger.error(f"AlphaVantage fetch_candles error: {e}")

        return candles

    async def get_latest_tick(self, symbol: str = "XAUUSD") -> Optional[Tick]:
        params = {
            "function": "CURRENCY_EXCHANGE_RATE",
            "from_currency": "XAU",
            "to_currency": "USD",
            "apikey": self.api_key,
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(AV_BASE_URL, params=params, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()
            rate_data = data.get("Realtime Currency Exchange Rate", {})
            price = float(rate_data.get("5. Exchange Rate", 0))
            if price == 0:
                return None
            return Tick(timestamp=datetime.utcnow(), bid=price - 0.15, ask=price + 0.15, symbol="XAU/USD")
        except Exception as e:
            logger.error(f"AlphaVantage tick error: {e}")
            return None

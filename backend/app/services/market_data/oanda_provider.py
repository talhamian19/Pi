"""
OANDA v20 REST API provider for XAUUSD (XAU_USD).
Requires OANDA practice or live account credentials.
"""
import aiohttp
from datetime import datetime, timezone
from typing import List, Optional
from loguru import logger

from app.services.market_data.base import BaseDataProvider, Candle, Tick
from app.core.config import settings


OANDA_PRACTICE_URL = "https://api-fxpractice.oanda.com"
OANDA_LIVE_URL = "https://api-fxtrade.oanda.com"

TIMEFRAME_MAP = {
    "M1": "M1", "M5": "M5", "M15": "M15",
    "H1": "H1", "H4": "H4", "D1": "D",
}


class OandaProvider(BaseDataProvider):
    name = "oanda"

    def __init__(self):
        self.api_key = settings.OANDA_API_KEY
        self.account_id = settings.OANDA_ACCOUNT_ID
        env = settings.OANDA_ENVIRONMENT
        self.base_url = OANDA_PRACTICE_URL if env == "practice" else OANDA_LIVE_URL
        self._headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    async def is_available(self) -> bool:
        if not self.api_key:
            return False
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}/v3/accounts/{self.account_id}/summary"
                async with session.get(url, headers=self._headers, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    return resp.status == 200
        except Exception:
            return False

    async def fetch_candles(
        self,
        symbol: str = "XAU_USD",
        timeframe: str = "H1",
        count: int = 500,
        start: Optional[datetime] = None,
        end: Optional[datetime] = None,
    ) -> List[Candle]:
        granularity = TIMEFRAME_MAP.get(timeframe, "H1")
        params = {
            "granularity": granularity,
            "price": "M",  # mid prices
        }
        if start and end:
            params["from"] = start.strftime("%Y-%m-%dT%H:%M:%SZ")
            params["to"] = end.strftime("%Y-%m-%dT%H:%M:%SZ")
        else:
            params["count"] = min(count, 5000)

        url = f"{self.base_url}/v3/instruments/{symbol}/candles"
        candles = []

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._headers, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    if resp.status != 200:
                        logger.warning(f"OANDA candles error: {resp.status}")
                        return []
                    data = await resp.json()

            for c in data.get("candles", []):
                if not c.get("complete", True):
                    continue
                mid = c["mid"]
                ts = datetime.fromisoformat(c["time"].replace("Z", "+00:00"))
                candles.append(Candle(
                    timestamp=ts,
                    open=float(mid["o"]),
                    high=float(mid["h"]),
                    low=float(mid["l"]),
                    close=float(mid["c"]),
                    volume=float(c.get("volume", 0)),
                    timeframe=timeframe,
                ))
        except Exception as e:
            logger.error(f"OANDA fetch_candles error: {e}")

        return candles

    async def get_latest_tick(self, symbol: str = "XAU_USD") -> Optional[Tick]:
        url = f"{self.base_url}/v3/accounts/{self.account_id}/pricing"
        params = {"instruments": symbol}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, headers=self._headers, params=params, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    if resp.status != 200:
                        return None
                    data = await resp.json()

            prices = data.get("prices", [])
            if not prices:
                return None
            p = prices[0]
            bid = float(p["bids"][0]["price"])
            ask = float(p["asks"][0]["price"])
            ts = datetime.fromisoformat(p["time"].replace("Z", "+00:00"))
            return Tick(timestamp=ts, bid=bid, ask=ask, symbol="XAU/USD")
        except Exception as e:
            logger.error(f"OANDA tick error: {e}")
            return None

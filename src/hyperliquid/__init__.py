"""Hyperliquid API client for whale tracking"""

import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
import aiohttp
from loguru import logger


class HyperliquidClient:
    """Client for Hyperliquid API"""

    def __init__(self, api_url: str = "https://api.hyperliquid.xyz", testnet: bool = False):
        self.api_url = api_url
        self.testnet = testnet
        self.session: Optional[aiohttp.ClientSession] = None

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def _post(self, endpoint: str, data: Dict[str, Any]) -> Any:
        """Make POST request to Hyperliquid API"""
        if not self.session:
            self.session = aiohttp.ClientSession()

        url = f"{self.api_url}/{endpoint}"

        try:
            async with self.session.post(url, json=data) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"API error: {response.status} - {await response.text()}")
                    return None
        except Exception as e:
            logger.error(f"Request failed: {e}")
            return None

    async def get_all_mids(self) -> Dict[str, float]:
        """Get current mid prices for all assets"""
        data = {"type": "allMids"}
        result = await self._post("info", data)
        return result if result else {}

    async def get_user_state(self, address: str) -> Optional[Dict[str, Any]]:
        """Get user state including positions"""
        data = {"type": "clearinghouseState", "user": address}
        return await self._post("info", data)

    async def get_user_fills(
        self, address: str, start_time: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get recent fills (trades) for a user"""
        data = {"type": "userFills", "user": address}
        if start_time:
            data["startTime"] = start_time

        result = await self._post("info", data)
        return result if result else []

    async def get_recent_trades(self, asset: str, limit: int = 100) -> List[Dict[str, Any]]:
        """Get recent trades for an asset"""
        data = {"type": "trades", "coin": asset, "limit": limit}
        result = await self._post("info", data)
        return result if result else []

    async def get_meta(self) -> Dict[str, Any]:
        """Get exchange metadata including available assets"""
        data = {"type": "meta"}
        result = await self._post("info", data)
        return result if result else {}

    async def get_funding_history(
        self, asset: str, start_time: Optional[int] = None, end_time: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get funding rate history"""
        data = {"type": "fundingHistory", "coin": asset}
        if start_time:
            data["startTime"] = start_time
        if end_time:
            data["endTime"] = end_time

        result = await self._post("info", data)
        return result if result else []

    async def get_leaderboard(self) -> List[Dict[str, Any]]:
        """Get leaderboard of top traders"""
        # Note: Hyperliquid doesn't have a public leaderboard API
        # This is a placeholder - you'd need to track known whale addresses
        return []

    async def subscribe_to_trades(self, asset: str):
        """Subscribe to real-time trades via WebSocket (placeholder)"""
        # Hyperliquid supports WebSocket subscriptions
        # This would require implementing WebSocket client
        pass

    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()

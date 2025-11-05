"""Hyperliquid Whale Detection Agent - monitors large trades and positions"""

import asyncio
from typing import List, Set, Dict
from datetime import datetime
from loguru import logger

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings
from src.models.whale import WhaleTrade, WhalePosition, WhaleWallet, TradeDirection, PositionSide
from src.hyperliquid import HyperliquidClient


class HyperliquidWhaleDetector(Agent):
    """Detects whale trades and positions on Hyperliquid"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="HyperliquidWhaleDetector",
            event_bus=event_bus,
            update_interval=settings.whale_detection_interval,
        )
        self.whale_threshold_usd = settings.whale_threshold_usd
        self.min_position_size_usd = settings.min_position_size_usd
        self.tracked_assets = settings.tracked_assets_list
        self.whale_addresses = settings.whale_addresses_list
        self.hl_client: HyperliquidClient = None
        self.processed_trades: Set[str] = set()
        self.known_whales: Dict[str, WhaleWallet] = {}
        self.all_assets: List[str] = []

    async def initialize(self) -> None:
        """Initialize Hyperliquid client and load assets"""
        logger.info(f"Initializing {self.name} agent...")

        # Initialize Hyperliquid client
        self.hl_client = HyperliquidClient(
            api_url=settings.hyperliquid_api_url, testnet=settings.hyperliquid_testnet
        )

        # Get available assets
        try:
            meta = await self.hl_client.get_meta()
            if meta and "universe" in meta:
                self.all_assets = [asset["name"] for asset in meta["universe"]]
                logger.info(f"Loaded {len(self.all_assets)} assets from Hyperliquid")

                # If specific assets are configured, filter to those
                if self.tracked_assets:
                    self.all_assets = [
                        asset for asset in self.all_assets if asset in self.tracked_assets
                    ]
                    logger.info(f"Filtered to {len(self.all_assets)} tracked assets")

        except Exception as e:
            logger.error(f"Failed to load assets from Hyperliquid: {e}")
            # Fallback to common assets
            self.all_assets = self.tracked_assets if self.tracked_assets else ["BTC", "ETH"]

        # Initialize known whale wallets
        for address in self.whale_addresses:
            self.known_whales[address] = WhaleWallet(
                address=address, label=f"Whale-{address[:8]}", tags=["known_whale"]
            )

        self.metrics.custom_metrics["tracked_assets"] = len(self.all_assets)
        self.metrics.custom_metrics["whale_trades_detected"] = 0
        self.metrics.custom_metrics["whale_positions_tracked"] = 0

        logger.info(
            f"{self.name} initialized. Tracking {len(self.all_assets)} assets, "
            f"{len(self.known_whales)} known whales"
        )

    async def update(self) -> None:
        """Scan for whale trades and positions"""
        try:
            # Scan recent trades for each asset
            for asset in self.all_assets[:5]:  # Limit to avoid rate limiting
                await self._scan_asset_trades(asset)

            # Check positions of known whales
            if self.known_whales:
                await self._check_whale_positions()

        except Exception as e:
            logger.error(f"Error in update loop: {e}")

    async def _scan_asset_trades(self, asset: str) -> None:
        """Scan recent trades for an asset"""
        try:
            trades = await self.hl_client.get_recent_trades(asset, limit=50)

            if not trades:
                return

            for trade in trades:
                await self._analyze_trade(asset, trade)

        except Exception as e:
            logger.debug(f"Error scanning trades for {asset}: {e}")

    async def _analyze_trade(self, asset: str, trade_data: Dict) -> None:
        """Analyze a trade to detect whale activity"""
        try:
            # Parse trade data (Hyperliquid specific format)
            # Example trade structure:
            # {
            #     "time": timestamp,
            #     "side": "A" or "B",  # A = ask (sell), B = bid (buy)
            #     "px": price,
            #     "sz": size,
            #     "hash": trade_hash
            # }

            trade_id = trade_data.get("hash", str(trade_data.get("time", "")))

            # Skip if already processed
            if trade_id in self.processed_trades:
                return

            price = float(trade_data.get("px", 0))
            size = float(trade_data.get("sz", 0))
            value_usd = price * size

            # Check if meets whale threshold
            if value_usd < self.whale_threshold_usd:
                return

            # Determine direction (A = sell, B = buy in Hyperliquid)
            side = trade_data.get("side", "")
            direction = TradeDirection.LONG if side == "B" else TradeDirection.SHORT

            # Extract wallet address (if available in trade data)
            # Note: Hyperliquid public API might not always expose wallet addresses
            # You may need to subscribe to WebSocket or use user fills API
            wallet_address = trade_data.get("user", "unknown")

            # Create whale trade
            whale_trade = WhaleTrade(
                trade_id=trade_id,
                wallet_address=wallet_address,
                asset=asset,
                direction=direction,
                size=size,
                price=price,
                value_usd=value_usd,
                timestamp=datetime.fromtimestamp(trade_data.get("time", 0) / 1000),
                is_liquidation=trade_data.get("liquidation", False),
                metadata=trade_data,
            )

            # Mark as processed
            self.processed_trades.add(trade_id)

            # Limit processed trades cache
            if len(self.processed_trades) > 1000:
                # Remove oldest 500
                self.processed_trades = set(list(self.processed_trades)[-500:])

            # Update metrics
            self.metrics.custom_metrics["whale_trades_detected"] = (
                self.metrics.custom_metrics.get("whale_trades_detected", 0) + 1
            )

            logger.info(f"🐋 {whale_trade}")

            # Publish whale trade event
            await self.publish_event(
                Event(
                    event_type=EventType.WHALE_DETECTED,
                    data={
                        "trade": {
                            "trade_id": whale_trade.trade_id,
                            "wallet_address": whale_trade.wallet_address,
                            "asset": whale_trade.asset,
                            "direction": whale_trade.direction.value,
                            "size": whale_trade.size,
                            "price": whale_trade.price,
                            "value_usd": whale_trade.value_usd,
                            "timestamp": whale_trade.timestamp.isoformat(),
                            "is_liquidation": whale_trade.is_liquidation,
                        }
                    },
                    source=self.name,
                    priority=9,
                )
            )

        except Exception as e:
            logger.debug(f"Error analyzing trade: {e}")

    async def _check_whale_positions(self) -> None:
        """Check positions of known whale wallets"""
        for address, whale_wallet in list(self.known_whales.items())[:3]:  # Limit checks
            try:
                user_state = await self.hl_client.get_user_state(address)

                if not user_state:
                    continue

                # Parse positions
                positions = user_state.get("assetPositions", [])

                for pos_data in positions:
                    position = await self._parse_position(address, pos_data)

                    if position and position.value_usd >= self.min_position_size_usd:
                        # Publish large position event
                        await self._publish_position_event(position)

            except Exception as e:
                logger.debug(f"Error checking whale {address}: {e}")

            # Small delay to avoid rate limiting
            await asyncio.sleep(0.5)

    async def _parse_position(self, address: str, pos_data: Dict) -> WhalePosition:
        """Parse position data from Hyperliquid"""
        try:
            # Example position structure
            position_obj = pos_data.get("position", {})
            size_str = position_obj.get("szi", "0")
            size = abs(float(size_str))
            entry_price = float(position_obj.get("entryPx", 0))

            # Get current price
            asset = pos_data.get("coin", "")
            prices = await self.hl_client.get_all_mids()
            current_price = float(prices.get(asset, entry_price))

            # Determine side
            side = PositionSide.LONG if float(size_str) > 0 else PositionSide.SHORT

            # Calculate P&L
            unrealized_pnl = float(position_obj.get("unrealizedPnl", 0))

            # Get leverage
            leverage_str = pos_data.get("leverage", {}).get("value", "1")
            leverage = float(leverage_str)

            value_usd = size * current_price

            return WhalePosition(
                wallet_address=address,
                asset=asset,
                side=side,
                size=size,
                entry_price=entry_price,
                current_price=current_price,
                unrealized_pnl=unrealized_pnl,
                leverage=leverage,
                value_usd=value_usd,
                timestamp=datetime.utcnow(),
                label=self.known_whales.get(address, WhaleWallet(address=address)).label,
            )

        except Exception as e:
            logger.debug(f"Error parsing position: {e}")
            return None

    async def _publish_position_event(self, position: WhalePosition) -> None:
        """Publish whale position event"""
        logger.info(f"🐋 {position}")

        self.metrics.custom_metrics["whale_positions_tracked"] = (
            self.metrics.custom_metrics.get("whale_positions_tracked", 0) + 1
        )

        await self.publish_event(
            Event(
                event_type=EventType.WHALE_TRANSACTION,  # Reusing event type
                data={
                    "position": {
                        "wallet_address": position.wallet_address,
                        "asset": position.asset,
                        "side": position.side.value,
                        "size": position.size,
                        "entry_price": position.entry_price,
                        "current_price": position.current_price,
                        "unrealized_pnl": position.unrealized_pnl,
                        "leverage": position.leverage,
                        "value_usd": position.value_usd,
                        "label": position.label,
                    }
                },
                source=self.name,
                priority=8,
            )
        )

    async def process_event(self, event: Event) -> None:
        """Process events (this agent mainly produces events)"""
        pass

    async def cleanup(self) -> None:
        """Cleanup resources"""
        if self.hl_client:
            await self.hl_client.close()
        logger.info(f"{self.name} cleaned up")

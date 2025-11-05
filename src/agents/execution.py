"""Execution Agent - places and manages trades"""

import uuid
import asyncio
from typing import Dict, List, Optional
from datetime import datetime
from loguru import logger
import ccxt

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings
from src.models.trading import Order, Position, OrderStatus, OrderType, SignalType


class ExecutionAgent(Agent):
    """Executes trades and manages positions"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="Execution", event_bus=event_bus, update_interval=settings.agent_update_interval
        )
        self.enable_live_trading = settings.enable_live_trading
        self.exchange: Optional[ccxt.Exchange] = None
        self.pending_approvals: List[Dict] = []
        self.active_orders: List[Order] = []
        self.active_positions: List[Position] = []

    async def initialize(self) -> None:
        """Initialize exchange connection"""
        logger.info(f"Initializing {self.name} agent...")

        # Initialize exchange (if live trading enabled)
        if self.enable_live_trading:
            try:
                # Initialize Binance (you can add more exchanges)
                if settings.binance_api_key and settings.binance_api_secret:
                    self.exchange = ccxt.binance(
                        {
                            "apiKey": settings.binance_api_key,
                            "secret": settings.binance_api_secret,
                            "enableRateLimit": True,
                        }
                    )
                    await self._test_connection()
                    logger.info("✅ Connected to Binance exchange")
                else:
                    logger.warning("No exchange API keys configured")

            except Exception as e:
                logger.error(f"Failed to initialize exchange: {e}")
                self.enable_live_trading = False
        else:
            logger.info("📝 Paper trading mode enabled (no real orders will be placed)")

        self.metrics.custom_metrics["live_trading"] = self.enable_live_trading
        self.metrics.custom_metrics["orders_placed"] = 0
        self.metrics.custom_metrics["orders_filled"] = 0
        self.metrics.custom_metrics["positions_opened"] = 0
        self.metrics.custom_metrics["positions_closed"] = 0

        logger.info(f"{self.name} initialized. Live trading: {self.enable_live_trading}")

    async def _test_connection(self) -> None:
        """Test exchange connection"""
        if self.exchange:
            balance = await asyncio.to_thread(self.exchange.fetch_balance)
            logger.debug(f"Exchange connection successful. Balance loaded.")

    async def _subscribe_events(self) -> None:
        """Subscribe to risk approval events"""
        self.event_bus.subscribe(EventType.RISK_APPROVED, self.handle_event)

    async def update(self) -> None:
        """Process pending approvals and manage positions"""
        # Process pending approved signals
        for approval_data in self.pending_approvals[:]:
            await self._execute_signal(approval_data)
            self.pending_approvals.remove(approval_data)

        # Monitor active positions
        await self._monitor_positions()

    async def process_event(self, event: Event) -> None:
        """Process events"""
        if event.event_type == EventType.RISK_APPROVED:
            logger.info(f"Received risk-approved signal for execution")
            self.pending_approvals.append(event.data)

    async def _execute_signal(self, approval_data: Dict) -> None:
        """Execute a risk-approved trading signal"""
        try:
            signal_data = approval_data["original_signal"]

            logger.info(
                f"Executing {signal_data['signal_type']} signal for {signal_data['symbol']} "
                f"@ ${signal_data['entry_price']:.2f}"
            )

            # Create order
            order_id = str(uuid.uuid4())
            order = Order(
                order_id=order_id,
                symbol=signal_data["symbol"],
                order_type=OrderType.MARKET,  # Use market orders for simplicity
                side=SignalType(signal_data["signal_type"]),
                quantity=signal_data["position_size_usd"] / signal_data["entry_price"],
                price=signal_data["entry_price"],
                status=OrderStatus.PENDING,
            )

            # Place order
            if self.enable_live_trading:
                success = await self._place_live_order(order)
            else:
                success = await self._place_paper_order(order)

            if success:
                self.active_orders.append(order)
                self.metrics.custom_metrics["orders_placed"] = (
                    self.metrics.custom_metrics.get("orders_placed", 0) + 1
                )

                # Publish order placed event
                await self.publish_event(
                    Event(
                        event_type=EventType.ORDER_PLACED,
                        data={
                            "order": {
                                "order_id": order.order_id,
                                "symbol": order.symbol,
                                "side": order.side.value,
                                "quantity": order.quantity,
                                "price": order.price,
                                "status": order.status.value,
                            }
                        },
                        source=self.name,
                        priority=8,
                    )
                )

                # Simulate immediate fill for paper trading
                if not self.enable_live_trading:
                    await self._fill_order(order, signal_data)

        except Exception as e:
            logger.error(f"Error executing signal: {e}")

    async def _place_live_order(self, order: Order) -> bool:
        """Place a real order on exchange"""
        try:
            if not self.exchange:
                logger.error("No exchange connection")
                return False

            # Prepare order parameters
            side = "buy" if order.side in [SignalType.LONG] else "sell"
            order_type = "market"

            # Place order
            result = await asyncio.to_thread(
                self.exchange.create_order,
                symbol=order.symbol,
                type=order_type,
                side=side,
                amount=order.quantity,
            )

            order.exchange_order_id = result["id"]
            order.status = OrderStatus.PLACED

            logger.info(f"✅ Live order placed: {order.order_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to place live order: {e}")
            order.status = OrderStatus.FAILED
            return False

    async def _place_paper_order(self, order: Order) -> bool:
        """Simulate placing an order (paper trading)"""
        try:
            # Simulate order placement
            await asyncio.sleep(0.1)  # Simulate network delay

            order.status = OrderStatus.PLACED
            logger.info(f"📝 Paper order placed: {order.order_id}")
            return True

        except Exception as e:
            logger.error(f"Failed to place paper order: {e}")
            order.status = OrderStatus.FAILED
            return False

    async def _fill_order(self, order: Order, signal_data: Dict) -> None:
        """Mark order as filled and create position"""
        try:
            order.status = OrderStatus.FILLED
            order.filled_quantity = order.quantity
            order.average_fill_price = order.price
            order.filled_at = datetime.utcnow()

            self.metrics.custom_metrics["orders_filled"] = (
                self.metrics.custom_metrics.get("orders_filled", 0) + 1
            )

            # Create position
            position_id = str(uuid.uuid4())
            position = Position(
                position_id=position_id,
                symbol=order.symbol,
                side=order.side,
                entry_price=order.average_fill_price,
                quantity=order.filled_quantity,
                current_price=order.average_fill_price,
                stop_loss=signal_data.get("stop_loss"),
                take_profit=signal_data.get("take_profit"),
                metadata={"signal_id": signal_data["signal_id"]},
            )

            self.active_positions.append(position)
            self.metrics.custom_metrics["positions_opened"] = (
                self.metrics.custom_metrics.get("positions_opened", 0) + 1
            )

            logger.info(
                f"✅ Order filled & position opened: {position.symbol} "
                f"({len(self.active_positions)} total)"
            )

            # Publish events
            await self.publish_event(
                Event(
                    event_type=EventType.ORDER_FILLED,
                    data={
                        "order": {
                            "order_id": order.order_id,
                            "symbol": order.symbol,
                            "side": order.side.value,
                            "filled_quantity": order.filled_quantity,
                            "average_fill_price": order.average_fill_price,
                        }
                    },
                    source=self.name,
                )
            )

            await self.publish_event(
                Event(
                    event_type=EventType.POSITION_OPENED,
                    data={
                        "position": {
                            "position_id": position.position_id,
                            "symbol": position.symbol,
                            "side": position.side.value,
                            "entry_price": position.entry_price,
                            "quantity": position.quantity,
                            "stop_loss": position.stop_loss,
                            "take_profit": position.take_profit,
                        }
                    },
                    source=self.name,
                    priority=7,
                )
            )

        except Exception as e:
            logger.error(f"Error filling order: {e}")

    async def _monitor_positions(self) -> None:
        """Monitor active positions for stop loss/take profit"""
        if not self.active_positions:
            return

        for position in self.active_positions[:]:
            try:
                # Get current price (simplified - should use real-time price feed)
                current_price = await self._get_current_price(position.symbol)

                if current_price:
                    position.update_pnl(current_price)

                    # Check if should close
                    if position.should_close():
                        await self._close_position(position)

            except Exception as e:
                logger.error(f"Error monitoring position {position.position_id}: {e}")

    async def _get_current_price(self, symbol: str) -> Optional[float]:
        """Get current price for a symbol"""
        try:
            if self.exchange and self.enable_live_trading:
                ticker = await asyncio.to_thread(self.exchange.fetch_ticker, symbol)
                return ticker["last"]
            else:
                # For paper trading, return None (position won't be closed)
                return None
        except Exception as e:
            logger.error(f"Error fetching price for {symbol}: {e}")
            return None

    async def _close_position(self, position: Position) -> None:
        """Close a position"""
        try:
            logger.info(
                f"Closing position: {position.symbol} "
                f"(P&L: ${position.unrealized_pnl:.2f}, {position.unrealized_pnl_percent:.2f}%)"
            )

            # Place closing order (simplified)
            # In production, you'd create a proper closing order

            self.active_positions.remove(position)
            self.metrics.custom_metrics["positions_closed"] = (
                self.metrics.custom_metrics.get("positions_closed", 0) + 1
            )

            # Publish position closed event
            await self.publish_event(
                Event(
                    event_type=EventType.POSITION_CLOSED,
                    data={
                        "position_id": position.position_id,
                        "symbol": position.symbol,
                        "pnl": position.unrealized_pnl,
                        "pnl_percent": position.unrealized_pnl_percent,
                    },
                    source=self.name,
                    priority=7,
                )
            )

        except Exception as e:
            logger.error(f"Error closing position: {e}")

    async def cleanup(self) -> None:
        """Cleanup resources"""
        self.active_orders.clear()
        self.active_positions.clear()
        self.pending_approvals.clear()
        logger.info(f"{self.name} cleaned up")

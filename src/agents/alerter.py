"""Alert Agent - sends notifications for whale trades and trading events"""

import asyncio
from typing import Optional
from datetime import datetime
from loguru import logger
import aiohttp

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings


class AlertAgent(Agent):
    """Sends alerts and notifications for important events"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="Alerter", event_bus=event_bus, update_interval=settings.agent_update_interval
        )
        self.telegram_enabled = False
        self.discord_enabled = False
        self.telegram_bot_token = settings.telegram_bot_token
        self.telegram_chat_id = settings.telegram_chat_id
        self.discord_webhook_url = settings.discord_webhook_url

    async def initialize(self) -> None:
        """Initialize notification services"""
        logger.info(f"Initializing {self.name} agent...")

        # Check Telegram configuration
        if self.telegram_bot_token and self.telegram_chat_id:
            self.telegram_enabled = True
            logger.info("✅ Telegram notifications enabled")
        else:
            logger.info("ℹ️  Telegram notifications disabled (no credentials)")

        # Check Discord configuration
        if self.discord_webhook_url:
            self.discord_enabled = True
            logger.info("✅ Discord notifications enabled")
        else:
            logger.info("ℹ️  Discord notifications disabled (no webhook URL)")

        self.metrics.custom_metrics["telegram_enabled"] = self.telegram_enabled
        self.metrics.custom_metrics["discord_enabled"] = self.discord_enabled
        self.metrics.custom_metrics["alerts_sent"] = 0

        logger.info(f"{self.name} initialized")

    async def _subscribe_events(self) -> None:
        """Subscribe to important events"""
        self.event_bus.subscribe(EventType.WHALE_DETECTED, self.handle_event)
        self.event_bus.subscribe(EventType.TRADING_SIGNAL, self.handle_event)
        self.event_bus.subscribe(EventType.ORDER_PLACED, self.handle_event)
        self.event_bus.subscribe(EventType.POSITION_OPENED, self.handle_event)
        self.event_bus.subscribe(EventType.POSITION_CLOSED, self.handle_event)
        self.event_bus.subscribe(EventType.RISK_REJECTED, self.handle_event)
        self.event_bus.subscribe(EventType.AGENT_ERROR, self.handle_event)

    async def update(self) -> None:
        """Regular update (not much to do for alert agent)"""
        pass

    async def process_event(self, event: Event) -> None:
        """Process events and send appropriate alerts"""
        try:
            message = self._format_message(event)

            if message:
                await self._send_alert(message, event.event_type)

        except Exception as e:
            logger.error(f"Error processing event for alert: {e}")

    def _format_message(self, event: Event) -> Optional[str]:
        """Format event into alert message"""
        try:
            if event.event_type == EventType.WHALE_DETECTED:
                tx = event.data["transaction"]
                return (
                    f"🐋 WHALE ALERT\n\n"
                    f"Type: {tx['type'].upper()}\n"
                    f"Token: {tx['token_symbol']}\n"
                    f"Amount: {tx['amount']:.2f}\n"
                    f"Value: ${tx['value_usd']:,.2f}\n"
                    f"Chain: {tx['chain']}\n"
                    f"Wallet: {tx['wallet_address'][:8]}...{tx['wallet_address'][-6:]}\n"
                    f"TX: {tx['tx_hash'][:10]}...\n"
                    f"Time: {tx['timestamp']}"
                )

            elif event.event_type == EventType.TRADING_SIGNAL:
                signal = event.data["signal"]
                return (
                    f"🎯 TRADING SIGNAL\n\n"
                    f"Action: {signal['signal_type'].upper()}\n"
                    f"Symbol: {signal['symbol']}\n"
                    f"Strategy: {signal['strategy_name']}\n"
                    f"Entry: ${signal['entry_price']:.2f}\n"
                    f"Stop Loss: ${signal.get('stop_loss', 0):.2f}\n"
                    f"Take Profit: ${signal.get('take_profit', 0):.2f}\n"
                    f"Position Size: ${signal['position_size_usd']:,.2f}\n"
                    f"Confidence: {signal['confidence']:.1%}"
                )

            elif event.event_type == EventType.ORDER_PLACED:
                order = event.data["order"]
                return (
                    f"📝 ORDER PLACED\n\n"
                    f"Symbol: {order['symbol']}\n"
                    f"Side: {order['side'].upper()}\n"
                    f"Quantity: {order['quantity']:.4f}\n"
                    f"Price: ${order.get('price', 0):.2f}\n"
                    f"Status: {order['status']}"
                )

            elif event.event_type == EventType.POSITION_OPENED:
                pos = event.data["position"]
                return (
                    f"✅ POSITION OPENED\n\n"
                    f"Symbol: {pos['symbol']}\n"
                    f"Side: {pos['side'].upper()}\n"
                    f"Entry: ${pos['entry_price']:.2f}\n"
                    f"Quantity: {pos['quantity']:.4f}\n"
                    f"Stop Loss: ${pos.get('stop_loss', 0):.2f}\n"
                    f"Take Profit: ${pos.get('take_profit', 0):.2f}"
                )

            elif event.event_type == EventType.POSITION_CLOSED:
                return (
                    f"🔒 POSITION CLOSED\n\n"
                    f"Symbol: {event.data['symbol']}\n"
                    f"P&L: ${event.data['pnl']:.2f} ({event.data['pnl_percent']:.2f}%)\n"
                    f"{'🟢 PROFIT' if event.data['pnl'] > 0 else '🔴 LOSS'}"
                )

            elif event.event_type == EventType.RISK_REJECTED:
                assessment = event.data["assessment"]
                signal = event.data["original_signal"]
                reasons = "\n".join([f"• {r}" for r in assessment["reasons"]])
                return (
                    f"⚠️ SIGNAL REJECTED\n\n"
                    f"Symbol: {signal['symbol']}\n"
                    f"Risk Level: {assessment['risk_level'].upper()}\n"
                    f"Reasons:\n{reasons}"
                )

            elif event.event_type == EventType.AGENT_ERROR:
                return (
                    f"❌ AGENT ERROR\n\n"
                    f"Agent: {event.data['agent_name']}\n"
                    f"Error: {event.data['error']}"
                )

            return None

        except Exception as e:
            logger.error(f"Error formatting message: {e}")
            return None

    async def _send_alert(self, message: str, event_type: EventType) -> None:
        """Send alert to all enabled channels"""
        tasks = []

        if self.telegram_enabled:
            tasks.append(self._send_telegram(message))

        if self.discord_enabled:
            tasks.append(self._send_discord(message))

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
            self.metrics.custom_metrics["alerts_sent"] = (
                self.metrics.custom_metrics.get("alerts_sent", 0) + 1
            )

        # Always log the alert
        logger.info(f"Alert sent: {event_type.value}")

    async def _send_telegram(self, message: str) -> None:
        """Send message via Telegram"""
        try:
            url = f"https://api.telegram.org/bot{self.telegram_bot_token}/sendMessage"
            data = {"chat_id": self.telegram_chat_id, "text": message, "parse_mode": "HTML"}

            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=data) as response:
                    if response.status != 200:
                        logger.error(f"Telegram API error: {response.status}")

        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")

    async def _send_discord(self, message: str) -> None:
        """Send message via Discord webhook"""
        try:
            data = {"content": message}

            async with aiohttp.ClientSession() as session:
                async with session.post(self.discord_webhook_url, json=data) as response:
                    if response.status not in [200, 204]:
                        logger.error(f"Discord webhook error: {response.status}")

        except Exception as e:
            logger.error(f"Failed to send Discord message: {e}")

    async def cleanup(self) -> None:
        """Cleanup resources"""
        logger.info(f"{self.name} cleaned up")

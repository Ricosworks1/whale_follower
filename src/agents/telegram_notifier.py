"""Telegram Notifier Agent - sends whale signals to Telegram"""

import asyncio
from typing import Optional
from datetime import datetime
from loguru import logger
import aiohttp

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings


class TelegramNotifier(Agent):
    """Sends whale trade signals to Telegram"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="TelegramNotifier", event_bus=event_bus, update_interval=5
        )
        self.bot_token = settings.telegram_bot_token
        self.chat_id = settings.telegram_chat_id
        self.enabled = False

    async def initialize(self) -> None:
        """Initialize Telegram bot"""
        logger.info(f"Initializing {self.name} agent...")

        # Check configuration
        if not self.bot_token or not self.chat_id:
            logger.error("❌ Telegram bot token and chat ID are required!")
            logger.error("Please set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env file")
            self.enabled = False
            return

        # Test connection
        try:
            await self._send_message("🐋 Whale Signal Bot Started!\n\nMonitoring Hyperliquid for whale trades...")
            self.enabled = True
            logger.info("✅ Telegram notifications enabled")
        except Exception as e:
            logger.error(f"Failed to connect to Telegram: {e}")
            self.enabled = False

        self.metrics.custom_metrics["messages_sent"] = 0

    async def _subscribe_events(self) -> None:
        """Subscribe to whale events"""
        self.event_bus.subscribe(EventType.WHALE_DETECTED, self.handle_event)
        self.event_bus.subscribe(EventType.WHALE_TRANSACTION, self.handle_event)
        self.event_bus.subscribe(EventType.AGENT_ERROR, self.handle_event)

    async def update(self) -> None:
        """Regular update (heartbeat every hour)"""
        # Send hourly status update
        if int(asyncio.get_event_loop().time()) % 3600 == 0:
            status = f"✅ Bot is running\n📊 Signals sent: {self.metrics.custom_metrics.get('messages_sent', 0)}"
            await self._send_message(status)

    async def process_event(self, event: Event) -> None:
        """Process events and send Telegram notifications"""
        if not self.enabled:
            return

        try:
            message = self._format_signal(event)

            if message:
                await self._send_message(message)
                self.metrics.custom_metrics["messages_sent"] = (
                    self.metrics.custom_metrics.get("messages_sent", 0) + 1
                )

        except Exception as e:
            logger.error(f"Error sending Telegram notification: {e}")

    def _format_signal(self, event: Event) -> Optional[str]:
        """Format event into Telegram message"""
        try:
            if event.event_type == EventType.WHALE_DETECTED:
                trade = event.data["trade"]

                # Direction emoji
                direction_emoji = "🟢 LONG" if trade["direction"] == "long" else "🔴 SHORT"

                # Liquidation warning
                liq_warning = "\n⚠️ LIQUIDATION" if trade.get("is_liquidation") else ""

                # Format wallet address
                addr = trade["wallet_address"]
                wallet_short = f"{addr[:6]}...{addr[-4:]}" if len(addr) > 10 else addr

                message = (
                    f"🐋 <b>WHALE TRADE DETECTED</b>\n\n"
                    f"{direction_emoji}\n"
                    f"Asset: <b>{trade['asset']}</b>\n"
                    f"Size: {trade['size']:.4f}\n"
                    f"Price: ${trade['price']:.2f}\n"
                    f"Value: <b>${trade['value_usd']:,.0f}</b>\n"
                    f"Wallet: <code>{wallet_short}</code>\n"
                    f"Time: {trade['timestamp'][:19]}"
                    f"{liq_warning}"
                )

                return message

            elif event.event_type == EventType.WHALE_TRANSACTION:
                position = event.data["position"]

                # Side emoji
                side_emoji = "📈 LONG" if position["side"] == "long" else "📉 SHORT"

                # P&L emoji
                pnl = position["unrealized_pnl"]
                pnl_emoji = "🟢" if pnl > 0 else "🔴"

                # Format wallet
                addr = position["wallet_address"]
                wallet_short = f"{addr[:6]}...{addr[-4:]}" if len(addr) > 10 else addr
                label = position.get("label", "")

                message = (
                    f"🐋 <b>WHALE POSITION</b>\n\n"
                    f"{side_emoji}\n"
                    f"Asset: <b>{position['asset']}</b>\n"
                    f"Size: {position['size']:.4f}\n"
                    f"Entry: ${position['entry_price']:.2f}\n"
                    f"Current: ${position['current_price']:.2f}\n"
                    f"Value: <b>${position['value_usd']:,.0f}</b>\n"
                    f"Leverage: {position['leverage']:.1f}x\n"
                    f"{pnl_emoji} P&L: ${pnl:,.2f}\n"
                    f"Wallet: <code>{wallet_short}</code>"
                )

                if label:
                    message += f"\nLabel: {label}"

                return message

            elif event.event_type == EventType.AGENT_ERROR:
                message = (
                    f"❌ <b>ERROR</b>\n\n"
                    f"Agent: {event.data['agent_name']}\n"
                    f"Error: {event.data['error']}"
                )
                return message

            return None

        except Exception as e:
            logger.error(f"Error formatting message: {e}")
            return None

    async def _send_message(self, message: str) -> None:
        """Send message via Telegram"""
        if not self.enabled:
            return

        try:
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            data = {
                "chat_id": self.chat_id,
                "text": message,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=data, timeout=10) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"Telegram API error: {response.status} - {error_text}")
                    else:
                        logger.debug("Telegram message sent successfully")

        except asyncio.TimeoutError:
            logger.error("Telegram request timed out")
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")

    async def cleanup(self) -> None:
        """Cleanup resources"""
        if self.enabled:
            try:
                await self._send_message("🛑 Whale Signal Bot Stopped")
            except:
                pass
        logger.info(f"{self.name} cleaned up")

"""Main entry point for Hyperliquid Whale Signal Bot"""

import asyncio
import signal
from typing import Optional
from loguru import logger

from src.config import settings
from src.utils.logger import setup_logging
from src.core.events import EventBus
from src.core.coordinator import AgentCoordinator
from src.agents.hyperliquid_whale_detector import HyperliquidWhaleDetector
from src.agents.telegram_notifier import TelegramNotifier


class HyperliquidWhaleBot:
    """Hyperliquid Whale Signal Bot"""

    def __init__(self) -> None:
        self.event_bus = EventBus()
        self.coordinator = AgentCoordinator(self.event_bus)
        self.running = False

    def setup_agents(self) -> None:
        """Initialize and register agents"""
        logger.info("Setting up agents...")

        # Create agents
        whale_detector = HyperliquidWhaleDetector(self.event_bus)
        telegram_notifier = TelegramNotifier(self.event_bus)

        # Register with coordinator
        self.coordinator.register_agent(whale_detector)
        self.coordinator.register_agent(telegram_notifier)

        logger.info("Agents registered")

    async def start(self) -> None:
        """Start the bot"""
        logger.info("=" * 80)
        logger.info("🐋 Hyperliquid Whale Signal Bot Starting...")
        logger.info("=" * 80)

        self.print_config()

        # Check Telegram configuration
        if not settings.telegram_bot_token or not settings.telegram_chat_id:
            logger.error("")
            logger.error("❌ ERROR: Telegram configuration missing!")
            logger.error("")
            logger.error("This bot requires Telegram to send whale signals.")
            logger.error("Please configure your .env file with:")
            logger.error("  TELEGRAM_BOT_TOKEN=your_bot_token")
            logger.error("  TELEGRAM_CHAT_ID=your_chat_id")
            logger.error("")
            logger.error("To get started:")
            logger.error("  1. Message @BotFather on Telegram to create a bot")
            logger.error("  2. Get your chat ID from @userinfobot")
            logger.error("  3. Add both to your .env file")
            logger.error("")
            raise ValueError("Telegram configuration required")

        # Setup agents
        self.setup_agents()

        # Start all agents
        await self.coordinator.start_all()

        self.running = True
        logger.info("✅ Bot is running! Whale signals will be sent to Telegram.")
        logger.info("Press Ctrl+C to stop")

    async def stop(self) -> None:
        """Stop the bot"""
        logger.info("Stopping bot...")
        self.running = False

        # Stop all agents
        await self.coordinator.stop_all()

        logger.info("✅ Bot stopped")

    async def run_forever(self) -> None:
        """Run the bot until interrupted"""
        await self.start()

        try:
            # Keep running
            while self.running:
                await asyncio.sleep(1)

                # Periodically print status (every 5 minutes)
                if int(asyncio.get_event_loop().time()) % 300 == 0:
                    self.print_status()

        except asyncio.CancelledError:
            pass
        finally:
            await self.stop()

    def print_config(self) -> None:
        """Print configuration"""
        logger.info("Configuration:")
        logger.info(f"  • Hyperliquid API: {settings.hyperliquid_api_url}")
        logger.info(f"  • Whale Threshold: ${settings.whale_threshold_usd:,.0f}")
        logger.info(f"  • Min Position Size: ${settings.min_position_size_usd:,.0f}")

        if settings.tracked_assets_list:
            logger.info(f"  • Tracked Assets: {', '.join(settings.tracked_assets_list)}")
        else:
            logger.info(f"  • Tracked Assets: ALL")

        if settings.whale_addresses_list:
            logger.info(f"  • Tracked Wallets: {len(settings.whale_addresses_list)}")

        logger.info(f"  • Telegram: ✅ Configured")

    def print_status(self) -> None:
        """Print bot status"""
        status = self.coordinator.get_agent_status()

        logger.info("=" * 80)
        logger.info(f"Status: {status['total_agents']} agents running")

        for agent_status in status["agents"]:
            metrics = agent_status["metrics"]
            custom = metrics.get("custom_metrics", {})

            if agent_status["name"] == "HyperliquidWhaleDetector":
                logger.info(
                    f"  • {agent_status['name']}: {agent_status['status']} | "
                    f"Trades: {custom.get('whale_trades_detected', 0)}, "
                    f"Positions: {custom.get('whale_positions_tracked', 0)}"
                )
            elif agent_status["name"] == "TelegramNotifier":
                logger.info(
                    f"  • {agent_status['name']}: {agent_status['status']} | "
                    f"Messages: {custom.get('messages_sent', 0)}"
                )
            else:
                logger.info(f"  • {agent_status['name']}: {agent_status['status']}")

        logger.info("=" * 80)


async def main() -> None:
    """Main entry point"""
    # Setup logging
    setup_logging()

    # Create bot
    bot = HyperliquidWhaleBot()

    # Setup signal handlers
    loop = asyncio.get_event_loop()

    def signal_handler() -> None:
        logger.info("Received shutdown signal")
        asyncio.create_task(bot.stop())
        loop.stop()

    # Register signal handlers
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, signal_handler)

    # Run bot
    try:
        await bot.run_forever()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    except ValueError as e:
        # Configuration error
        logger.error(str(e))
        return
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        # Cleanup
        if bot.running:
            await bot.stop()


if __name__ == "__main__":
    asyncio.run(main())

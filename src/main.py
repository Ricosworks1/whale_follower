"""Main entry point for Whale Follower bot"""

import asyncio
import signal
from typing import Optional
from loguru import logger

from src.config import settings
from src.utils.logger import setup_logging
from src.core.events import EventBus
from src.core.coordinator import AgentCoordinator
from src.agents.whale_detector import WhaleDetectorAgent
from src.agents.strategy_analyzer import StrategyAnalyzerAgent
from src.agents.risk_manager import RiskManagerAgent
from src.agents.execution import ExecutionAgent
from src.agents.alerter import AlertAgent


class WhaleFollowerBot:
    """Main bot controller"""

    def __init__(self) -> None:
        self.event_bus = EventBus()
        self.coordinator = AgentCoordinator(self.event_bus)
        self.running = False
        self._health_monitor_task: Optional[asyncio.Task] = None

    def setup_agents(self) -> None:
        """Initialize and register all agents"""
        logger.info("Setting up agents...")

        # Create and register agents
        whale_detector = WhaleDetectorAgent(self.event_bus)
        strategy_analyzer = StrategyAnalyzerAgent(self.event_bus)
        risk_manager = RiskManagerAgent(self.event_bus)
        execution = ExecutionAgent(self.event_bus)
        alerter = AlertAgent(self.event_bus)

        # Register with coordinator
        self.coordinator.register_agent(whale_detector)
        self.coordinator.register_agent(strategy_analyzer)
        self.coordinator.register_agent(risk_manager)
        self.coordinator.register_agent(execution)
        self.coordinator.register_agent(alerter)

        logger.info("All agents registered")

    async def start(self) -> None:
        """Start the bot"""
        logger.info("=" * 80)
        logger.info("🐋 Whale Follower Bot Starting...")
        logger.info("=" * 80)

        self.print_config()

        # Setup agents
        self.setup_agents()

        # Start all agents
        await self.coordinator.start_all()

        # Start health monitor
        self._health_monitor_task = asyncio.create_task(self.coordinator.monitor_health())

        self.running = True
        logger.info("✅ Whale Follower Bot is running!")
        logger.info("Press Ctrl+C to stop")

    async def stop(self) -> None:
        """Stop the bot"""
        logger.info("Stopping Whale Follower Bot...")
        self.running = False

        # Stop health monitor
        if self._health_monitor_task:
            self._health_monitor_task.cancel()
            try:
                await self._health_monitor_task
            except asyncio.CancelledError:
                pass

        # Stop all agents
        await self.coordinator.stop_all()

        logger.info("✅ Whale Follower Bot stopped")

    async def run_forever(self) -> None:
        """Run the bot until interrupted"""
        await self.start()

        try:
            # Keep running
            while self.running:
                await asyncio.sleep(1)

                # Periodically print status
                if int(asyncio.get_event_loop().time()) % 60 == 0:
                    self.print_status()

        except asyncio.CancelledError:
            pass
        finally:
            await self.stop()

    def print_config(self) -> None:
        """Print configuration"""
        logger.info("Configuration:")
        logger.info(f"  • Whale Threshold: ${settings.whale_threshold_usd:,.0f}")
        logger.info(f"  • Max Position Size: ${settings.max_position_size_usd:,.0f}")
        logger.info(f"  • Max Portfolio Risk: {settings.max_portfolio_risk_percent}%")
        logger.info(
            f"  • Live Trading: {'✅ ENABLED' if settings.enable_live_trading else '📝 PAPER MODE'}"
        )
        logger.info(f"  • Telegram Alerts: {'✅' if settings.telegram_bot_token else '❌'}")
        logger.info(f"  • Discord Alerts: {'✅' if settings.discord_webhook_url else '❌'}")

    def print_status(self) -> None:
        """Print bot status"""
        status = self.coordinator.get_agent_status()

        logger.info("=" * 80)
        logger.info(f"Status: {status['total_agents']} agents running")

        for agent_status in status["agents"]:
            metrics = agent_status["metrics"]
            logger.info(
                f"  • {agent_status['name']}: {agent_status['status']} "
                f"(Events: {metrics['events_processed']}, "
                f"Uptime: {metrics['uptime_seconds']:.0f}s)"
            )

        logger.info("=" * 80)


async def main() -> None:
    """Main entry point"""
    # Setup logging
    setup_logging()

    # Create bot
    bot = WhaleFollowerBot()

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
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
    finally:
        # Cleanup
        if bot.running:
            await bot.stop()


if __name__ == "__main__":
    asyncio.run(main())

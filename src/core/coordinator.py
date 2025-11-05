"""Agent Coordinator - orchestrates the agent swarm"""

import asyncio
from typing import List, Dict, Any
from loguru import logger

from src.core.agent import Agent, AgentStatus
from src.core.events import EventBus, Event, EventType


class AgentCoordinator:
    """Coordinates all agents in the swarm"""

    def __init__(self, event_bus: EventBus) -> None:
        self.event_bus = event_bus
        self.agents: List[Agent] = []
        self._running = False

    def register_agent(self, agent: Agent) -> None:
        """Register an agent with the coordinator"""
        self.agents.append(agent)
        logger.info(f"Registered agent: {agent.name}")

    async def start_all(self) -> None:
        """Start all registered agents"""
        self._running = True
        logger.info(f"Starting {len(self.agents)} agents...")

        # Start event bus first
        await self.event_bus.start()

        # Start all agents
        start_tasks = [agent.start() for agent in self.agents]
        await asyncio.gather(*start_tasks)

        logger.info("All agents started successfully")

    async def stop_all(self) -> None:
        """Stop all agents"""
        self._running = False
        logger.info(f"Stopping {len(self.agents)} agents...")

        # Stop all agents
        stop_tasks = [agent.stop() for agent in self.agents]
        await asyncio.gather(*stop_tasks, return_exceptions=True)

        # Stop event bus
        await self.event_bus.stop()

        logger.info("All agents stopped")

    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all agents"""
        return {
            "total_agents": len(self.agents),
            "agents": [agent.get_status() for agent in self.agents],
            "running": self._running,
        }

    async def monitor_health(self) -> None:
        """Monitor agent health and restart failed agents"""
        while self._running:
            try:
                for agent in self.agents:
                    if agent.status == AgentStatus.ERROR:
                        logger.warning(f"Agent {agent.name} is in error state, restarting...")
                        await agent.stop()
                        await asyncio.sleep(2)
                        await agent.start()

                await asyncio.sleep(30)  # Check every 30 seconds

            except Exception as e:
                logger.error(f"Error in health monitor: {e}")
                await asyncio.sleep(10)

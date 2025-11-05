"""Base agent class for the agent swarm"""

import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any
from loguru import logger

from src.core.events import Event, EventBus, EventType


class AgentStatus(Enum):
    """Agent status states"""

    IDLE = "idle"
    RUNNING = "running"
    PROCESSING = "processing"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class AgentMetrics:
    """Agent performance metrics"""

    events_processed: int = 0
    events_published: int = 0
    errors: int = 0
    last_activity: Optional[datetime] = None
    uptime_seconds: float = 0.0
    custom_metrics: Dict[str, Any] = field(default_factory=dict)


class Agent(ABC):
    """Base class for all agents in the swarm"""

    def __init__(self, name: str, event_bus: EventBus, update_interval: int = 5) -> None:
        """
        Initialize the agent

        Args:
            name: Unique name for the agent
            event_bus: Event bus for communication
            update_interval: How often to run the update loop (seconds)
        """
        self.name = name
        self.event_bus = event_bus
        self.update_interval = update_interval
        self.status = AgentStatus.IDLE
        self.metrics = AgentMetrics()
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._start_time: Optional[datetime] = None

    async def start(self) -> None:
        """Start the agent"""
        if self._running:
            logger.warning(f"Agent {self.name} is already running")
            return

        self._running = True
        self._start_time = datetime.utcnow()
        self.status = AgentStatus.RUNNING

        # Subscribe to events
        await self._subscribe_events()

        # Initialize agent
        await self.initialize()

        # Start main loop
        self._task = asyncio.create_task(self._run())

        # Publish agent started event
        await self.event_bus.publish(
            Event(
                event_type=EventType.AGENT_STARTED,
                data={"agent_name": self.name, "status": self.status.value},
                source=self.name,
            )
        )

        logger.info(f"Agent {self.name} started")

    async def stop(self) -> None:
        """Stop the agent"""
        if not self._running:
            return

        self._running = False
        self.status = AgentStatus.STOPPED

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        await self.cleanup()

        # Publish agent stopped event
        await self.event_bus.publish(
            Event(
                event_type=EventType.AGENT_STOPPED,
                data={"agent_name": self.name, "metrics": self._get_metrics_dict()},
                source=self.name,
            )
        )

        logger.info(f"Agent {self.name} stopped")

    async def _run(self) -> None:
        """Main agent loop"""
        while self._running:
            try:
                # Update agent
                await self.update()

                # Update metrics
                self.metrics.last_activity = datetime.utcnow()
                if self._start_time:
                    self.metrics.uptime_seconds = (
                        datetime.utcnow() - self._start_time
                    ).total_seconds()

                # Wait for next update
                await asyncio.sleep(self.update_interval)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in agent {self.name}: {e}", exc_info=True)
                self.metrics.errors += 1
                self.status = AgentStatus.ERROR

                # Publish error event
                await self.event_bus.publish(
                    Event(
                        event_type=EventType.AGENT_ERROR,
                        data={"agent_name": self.name, "error": str(e)},
                        source=self.name,
                        priority=10,
                    )
                )

                # Wait before retrying
                await asyncio.sleep(5)

                # Reset to running if still active
                if self._running:
                    self.status = AgentStatus.RUNNING

    async def _subscribe_events(self) -> None:
        """Subscribe to relevant events (implemented by subclasses)"""
        pass

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the agent (implemented by subclasses)"""
        pass

    @abstractmethod
    async def update(self) -> None:
        """Update method called every interval (implemented by subclasses)"""
        pass

    async def cleanup(self) -> None:
        """Cleanup when agent stops (implemented by subclasses)"""
        pass

    async def publish_event(self, event: Event) -> None:
        """Publish an event to the event bus"""
        await self.event_bus.publish(event)
        self.metrics.events_published += 1

    async def handle_event(self, event: Event) -> None:
        """Handle an event (implemented by subclasses)"""
        self.metrics.events_processed += 1
        self.status = AgentStatus.PROCESSING
        try:
            await self.process_event(event)
        finally:
            self.status = AgentStatus.RUNNING

    @abstractmethod
    async def process_event(self, event: Event) -> None:
        """Process an event (implemented by subclasses)"""
        pass

    def _get_metrics_dict(self) -> Dict[str, Any]:
        """Get metrics as dictionary"""
        return {
            "events_processed": self.metrics.events_processed,
            "events_published": self.metrics.events_published,
            "errors": self.metrics.errors,
            "uptime_seconds": self.metrics.uptime_seconds,
            "last_activity": (
                self.metrics.last_activity.isoformat() if self.metrics.last_activity else None
            ),
            "custom_metrics": self.metrics.custom_metrics,
        }

    def get_status(self) -> Dict[str, Any]:
        """Get agent status"""
        return {
            "name": self.name,
            "status": self.status.value,
            "metrics": self._get_metrics_dict(),
        }

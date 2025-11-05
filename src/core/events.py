"""Event system for agent communication"""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional
from loguru import logger


class EventType(Enum):
    """Types of events in the system"""

    # Whale detection events
    WHALE_DETECTED = "whale_detected"
    WHALE_TRANSACTION = "whale_transaction"

    # Trading signals
    TRADING_SIGNAL = "trading_signal"
    ENTRY_SIGNAL = "entry_signal"
    EXIT_SIGNAL = "exit_signal"

    # Risk management
    RISK_ALERT = "risk_alert"
    RISK_APPROVED = "risk_approved"
    RISK_REJECTED = "risk_rejected"

    # Execution events
    ORDER_PLACED = "order_placed"
    ORDER_FILLED = "order_filled"
    ORDER_CANCELLED = "order_cancelled"
    POSITION_OPENED = "position_opened"
    POSITION_CLOSED = "position_closed"

    # System events
    AGENT_STARTED = "agent_started"
    AGENT_STOPPED = "agent_stopped"
    AGENT_ERROR = "agent_error"
    SYSTEM_ALERT = "system_alert"


@dataclass
class Event:
    """Event object for inter-agent communication"""

    event_type: EventType
    data: Dict[str, Any]
    source: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    event_id: Optional[str] = None
    priority: int = 0  # Higher priority events processed first

    def __post_init__(self) -> None:
        if self.event_id is None:
            self.event_id = f"{self.event_type.value}_{self.timestamp.timestamp()}"


class EventBus:
    """Central event bus for agent communication"""

    def __init__(self) -> None:
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self._event_queue: asyncio.Queue = asyncio.Queue()
        self._running = False
        self._processor_task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Start the event bus"""
        self._running = True
        self._processor_task = asyncio.create_task(self._process_events())
        logger.info("Event bus started")

    async def stop(self) -> None:
        """Stop the event bus"""
        self._running = False
        if self._processor_task:
            self._processor_task.cancel()
            try:
                await self._processor_task
            except asyncio.CancelledError:
                pass
        logger.info("Event bus stopped")

    def subscribe(self, event_type: EventType, callback: Callable) -> None:
        """Subscribe to an event type"""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(callback)
        logger.debug(f"Subscribed to {event_type.value}")

    def unsubscribe(self, event_type: EventType, callback: Callable) -> None:
        """Unsubscribe from an event type"""
        if event_type in self._subscribers:
            self._subscribers[event_type].remove(callback)
            logger.debug(f"Unsubscribed from {event_type.value}")

    async def publish(self, event: Event) -> None:
        """Publish an event to the bus"""
        await self._event_queue.put(event)
        logger.debug(
            f"Event published: {event.event_type.value} from {event.source} "
            f"(priority: {event.priority})"
        )

    async def _process_events(self) -> None:
        """Process events from the queue"""
        while self._running:
            try:
                # Get events from queue (with timeout to allow checking _running)
                try:
                    event = await asyncio.wait_for(self._event_queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue

                # Notify all subscribers
                if event.event_type in self._subscribers:
                    for callback in self._subscribers[event.event_type]:
                        try:
                            if asyncio.iscoroutinefunction(callback):
                                await callback(event)
                            else:
                                callback(event)
                        except Exception as e:
                            logger.error(
                                f"Error in event handler for {event.event_type.value}: {e}"
                            )

                self._event_queue.task_done()

            except Exception as e:
                logger.error(f"Error processing events: {e}")
                await asyncio.sleep(1)

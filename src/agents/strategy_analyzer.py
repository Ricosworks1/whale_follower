"""Strategy Analyzer Agent - evaluates whale transactions using multiple strategies"""

from typing import List, Dict
from loguru import logger

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings
from src.models.whale import WhaleTransaction, ChainType, TransactionType
from src.models.trading import TradingSignal
from src.strategies.base import BaseStrategy, StrategyConfig
from src.strategies.copy_trading import CopyTradingStrategy
from src.strategies.reversal import ReversalStrategy
from src.strategies.smart_money import SmartMoneyFlowStrategy


class StrategyAnalyzerAgent(Agent):
    """Analyzes whale transactions and generates trading signals using multiple strategies"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="StrategyAnalyzer",
            event_bus=event_bus,
            update_interval=settings.strategy_evaluation_interval,
        )
        self.strategies: List[BaseStrategy] = []
        self.pending_whales: List[Dict] = []

    async def initialize(self) -> None:
        """Initialize trading strategies"""
        logger.info(f"Initializing {self.name} agent...")

        # Initialize Copy Trading Strategy
        copy_config = StrategyConfig(
            name="CopyTrading",
            enabled=True,
            min_confidence=0.65,
            max_position_size_usd=settings.max_position_size_usd,
            use_stop_loss=True,
            use_take_profit=True,
            parameters={
                "follow_ratio": 0.01,  # Follow with 1% of whale size
                "min_whale_size_usd": 100000.0,
                "stop_loss_percent": 2.0,
                "take_profit_percent": 5.0,
            },
        )
        self.strategies.append(CopyTradingStrategy(copy_config))

        # Initialize Reversal Strategy
        reversal_config = StrategyConfig(
            name="Reversal",
            enabled=True,
            min_confidence=0.60,
            max_position_size_usd=settings.max_position_size_usd * 0.8,
            use_stop_loss=True,
            use_take_profit=True,
            parameters={
                "reversal_threshold_usd": 500000.0,
                "position_ratio": 0.005,
                "stop_loss_percent": 3.0,
                "take_profit_percent": 8.0,
            },
        )
        self.strategies.append(ReversalStrategy(reversal_config))

        # Initialize Smart Money Flow Strategy
        smart_money_config = StrategyConfig(
            name="SmartMoneyFlow",
            enabled=True,
            min_confidence=0.70,
            max_position_size_usd=settings.max_position_size_usd,
            use_stop_loss=True,
            use_take_profit=True,
            parameters={
                "lookback_minutes": 60,
                "flow_threshold": 1000000.0,
                "stop_loss_percent": 2.5,
                "take_profit_percent": 6.0,
            },
        )
        self.strategies.append(SmartMoneyFlowStrategy(smart_money_config))

        self.metrics.custom_metrics["strategies_loaded"] = len(self.strategies)
        self.metrics.custom_metrics["signals_generated"] = 0

        logger.info(f"{self.name} initialized with {len(self.strategies)} strategies")

    async def _subscribe_events(self) -> None:
        """Subscribe to whale detection events"""
        self.event_bus.subscribe(EventType.WHALE_DETECTED, self.handle_event)

    async def update(self) -> None:
        """Process pending whale transactions"""
        if not self.pending_whales:
            return

        # Process pending whales
        for whale_data in self.pending_whales[:]:
            await self._analyze_whale_transaction(whale_data)
            self.pending_whales.remove(whale_data)

    async def process_event(self, event: Event) -> None:
        """Process whale detection events"""
        if event.event_type == EventType.WHALE_DETECTED:
            logger.info(f"Received whale detection event from {event.source}")

            # Add to pending queue
            self.pending_whales.append(event.data["transaction"])

            # Analyze immediately (also gets processed in update loop)
            await self._analyze_whale_transaction(event.data["transaction"])

    async def _analyze_whale_transaction(self, whale_data: Dict) -> None:
        """Analyze whale transaction with all strategies"""
        try:
            # Convert dict to WhaleTransaction object
            whale_tx = self._dict_to_whale_tx(whale_data)

            logger.info(f"Analyzing whale transaction: {whale_tx.tx_hash[:10]}...")

            # Run all enabled strategies
            for strategy in self.strategies:
                if not strategy.config.enabled:
                    continue

                try:
                    signal = await strategy.analyze(whale_tx)

                    if signal:
                        logger.info(
                            f"🎯 Signal generated by {strategy.name}: {signal.signal_type.value} "
                            f"{signal.symbol} @ ${signal.entry_price:.2f} "
                            f"(Confidence: {signal.confidence:.1%})"
                        )

                        # Publish trading signal event
                        await self.publish_event(
                            Event(
                                event_type=EventType.TRADING_SIGNAL,
                                data={
                                    "signal": {
                                        "signal_id": signal.signal_id,
                                        "signal_type": signal.signal_type.value,
                                        "symbol": signal.symbol,
                                        "strategy_name": signal.strategy_name,
                                        "confidence": signal.confidence,
                                        "entry_price": signal.entry_price,
                                        "stop_loss": signal.stop_loss,
                                        "take_profit": signal.take_profit,
                                        "position_size_usd": signal.position_size_usd,
                                        "whale_tx_hash": signal.whale_tx_hash,
                                        "metadata": signal.metadata,
                                    }
                                },
                                source=self.name,
                                priority=7,
                            )
                        )

                        self.metrics.custom_metrics["signals_generated"] = (
                            self.metrics.custom_metrics.get("signals_generated", 0) + 1
                        )

                except Exception as e:
                    logger.error(f"Error in strategy {strategy.name}: {e}")

        except Exception as e:
            logger.error(f"Error analyzing whale transaction: {e}")

    def _dict_to_whale_tx(self, data: Dict) -> WhaleTransaction:
        """Convert dictionary to WhaleTransaction object"""
        from datetime import datetime

        return WhaleTransaction(
            tx_hash=data["tx_hash"],
            chain=ChainType(data["chain"]),
            wallet_address=data["wallet_address"],
            transaction_type=TransactionType(data["type"]),
            token_symbol=data["token_symbol"],
            token_address="",  # Not in event data
            amount=data["amount"],
            value_usd=data["value_usd"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            from_address=data["from_address"],
            to_address=data["to_address"],
        )

    async def cleanup(self) -> None:
        """Cleanup resources"""
        self.strategies.clear()
        self.pending_whales.clear()
        logger.info(f"{self.name} cleaned up")

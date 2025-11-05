"""Smart Money Flow Strategy - tracks cumulative whale activity"""

import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from collections import defaultdict

from src.strategies.base import BaseStrategy, StrategyConfig
from src.models.whale import WhaleTransaction, TransactionType
from src.models.trading import TradingSignal, SignalType


class SmartMoneyFlowStrategy(BaseStrategy):
    """
    Smart Money Flow strategy that tracks cumulative whale activity

    Analyzes net flow of whale transactions over time to identify trends.
    When whales are accumulating, generate long signals.
    When whales are distributing, generate short signals.
    """

    def __init__(self, config: StrategyConfig) -> None:
        super().__init__(config)

        # Strategy-specific parameters
        self.lookback_minutes = config.parameters.get("lookback_minutes", 60)
        self.flow_threshold = config.parameters.get("flow_threshold", 1000000.0)  # $1M net flow

        # Track whale transactions by token
        self.transaction_history: Dict[str, List[WhaleTransaction]] = defaultdict(list)

    async def analyze(self, whale_tx: WhaleTransaction) -> Optional[TradingSignal]:
        """Analyze cumulative whale flow for trading signals"""

        # Add transaction to history
        self.transaction_history[whale_tx.token_symbol].append(whale_tx)

        # Clean old transactions
        self._clean_old_transactions(whale_tx.token_symbol)

        # Calculate net flow
        net_flow = self._calculate_net_flow(whale_tx.token_symbol)

        # Determine if flow is significant
        if abs(net_flow) < self.flow_threshold:
            return None

        # Generate signal based on flow direction
        if net_flow > 0:
            # Positive flow = accumulation = bullish
            signal_type = SignalType.LONG
            confidence = min(0.85, 0.6 + (net_flow / self.flow_threshold) * 0.1)
        else:
            # Negative flow = distribution = bearish
            signal_type = SignalType.SHORT
            confidence = min(0.85, 0.6 + (abs(net_flow) / self.flow_threshold) * 0.1)

        # Calculate position size
        position_size = self.calculate_position_size(whale_tx, confidence)

        # Get entry price (simplified)
        entry_price = whale_tx.value_usd / whale_tx.amount if whale_tx.amount > 0 else None

        if not entry_price:
            return None

        # Create trading signal
        signal = TradingSignal(
            signal_id=str(uuid.uuid4()),
            signal_type=signal_type,
            symbol=whale_tx.token_symbol,
            strategy_name=self.name,
            confidence=confidence,
            entry_price=entry_price,
            stop_loss=self.calculate_stop_loss(entry_price, signal_type.value),
            take_profit=self.calculate_take_profit(entry_price, signal_type.value),
            position_size_usd=position_size,
            timestamp=datetime.utcnow(),
            whale_tx_hash=whale_tx.tx_hash,
            metadata={
                "strategy_type": "smart_money_flow",
                "net_flow_usd": net_flow,
                "transaction_count": len(self.transaction_history[whale_tx.token_symbol]),
                "lookback_minutes": self.lookback_minutes,
            },
        )

        # Validate signal
        if not self.validate_signal(signal):
            return None

        return signal

    def calculate_position_size(
        self, whale_tx: WhaleTransaction, confidence: float
    ) -> float:
        """Calculate position size based on net flow and confidence"""

        # Base position size
        base_size = self.config.max_position_size_usd * 0.5

        # Adjust by confidence
        adjusted_size = base_size * confidence

        # Cap at max position size
        return min(adjusted_size, self.config.max_position_size_usd)

    def _calculate_net_flow(self, token_symbol: str) -> float:
        """Calculate net flow for a token (buys - sells)"""
        net_flow = 0.0

        for tx in self.transaction_history[token_symbol]:
            if tx.transaction_type == TransactionType.BUY:
                net_flow += tx.value_usd
            elif tx.transaction_type == TransactionType.SELL:
                net_flow -= tx.value_usd
            # Ignore transfers and swaps for now

        return net_flow

    def _clean_old_transactions(self, token_symbol: str) -> None:
        """Remove transactions older than lookback period"""
        cutoff_time = datetime.utcnow() - timedelta(minutes=self.lookback_minutes)

        self.transaction_history[token_symbol] = [
            tx
            for tx in self.transaction_history[token_symbol]
            if tx.timestamp > cutoff_time
        ]

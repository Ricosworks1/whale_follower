"""Copy Trading Strategy - follows whale trades"""

import uuid
from datetime import datetime
from typing import Optional

from src.strategies.base import BaseStrategy, StrategyConfig
from src.models.whale import WhaleTransaction, TransactionType
from src.models.trading import TradingSignal, SignalType


class CopyTradingStrategy(BaseStrategy):
    """
    Copy trading strategy that follows whale trades

    When a whale buys, we buy. When a whale sells, we sell.
    Position size is proportional to whale transaction size.
    """

    def __init__(self, config: StrategyConfig) -> None:
        super().__init__(config)

        # Strategy-specific parameters
        self.follow_ratio = config.parameters.get("follow_ratio", 0.01)  # 1% of whale trade
        self.min_whale_size_usd = config.parameters.get("min_whale_size_usd", 100000.0)

    async def analyze(self, whale_tx: WhaleTransaction) -> Optional[TradingSignal]:
        """Analyze whale transaction and generate copy trading signal"""

        # Only follow transactions above minimum size
        if whale_tx.value_usd < self.min_whale_size_usd:
            return None

        # Determine signal type based on transaction type
        if whale_tx.transaction_type == TransactionType.BUY:
            signal_type = SignalType.LONG
            confidence = 0.7  # Base confidence for copy trading
        elif whale_tx.transaction_type == TransactionType.SELL:
            signal_type = SignalType.SHORT
            confidence = 0.65
        else:
            # For transfers and swaps, use heuristics
            # This is simplified - in production you'd analyze more carefully
            if whale_tx.value_usd > 500000:
                signal_type = SignalType.LONG
                confidence = 0.6
            else:
                return None

        # Calculate position size
        position_size = self.calculate_position_size(whale_tx, confidence)

        # Get current price (simplified - should use price oracle)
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
                "whale_wallet": whale_tx.wallet_address,
                "whale_amount": whale_tx.amount,
                "whale_value_usd": whale_tx.value_usd,
                "chain": whale_tx.chain.value,
            },
        )

        # Validate signal
        if not self.validate_signal(signal):
            return None

        return signal

    def calculate_position_size(
        self, whale_tx: WhaleTransaction, confidence: float
    ) -> float:
        """Calculate position size as a fraction of whale transaction"""

        # Base position size is follow_ratio of whale transaction
        base_size = whale_tx.value_usd * self.follow_ratio

        # Adjust by confidence
        adjusted_size = base_size * confidence

        # Cap at max position size
        return min(adjusted_size, self.config.max_position_size_usd)

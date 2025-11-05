"""Reversal Strategy - takes opposite positions to whales"""

import uuid
from datetime import datetime
from typing import Optional

from src.strategies.base import BaseStrategy, StrategyConfig
from src.models.whale import WhaleTransaction, TransactionType
from src.models.trading import TradingSignal, SignalType


class ReversalStrategy(BaseStrategy):
    """
    Reversal strategy that takes opposite positions to whales

    Theory: When whales dump, it creates buying opportunities.
    When whales accumulate heavily, market might be overbought.
    """

    def __init__(self, config: StrategyConfig) -> None:
        super().__init__(config)

        # Strategy-specific parameters
        self.reversal_threshold_usd = config.parameters.get(
            "reversal_threshold_usd", 500000.0
        )
        self.position_ratio = config.parameters.get("position_ratio", 0.005)  # 0.5% of whale

    async def analyze(self, whale_tx: WhaleTransaction) -> Optional[TradingSignal]:
        """Analyze whale transaction for reversal opportunities"""

        # Only look for reversals on large transactions
        if whale_tx.value_usd < self.reversal_threshold_usd:
            return None

        # Determine signal type (opposite of whale action)
        if whale_tx.transaction_type == TransactionType.SELL:
            # Whale selling = potential buying opportunity
            signal_type = SignalType.LONG
            confidence = 0.65
        elif whale_tx.transaction_type == TransactionType.BUY:
            # Whale buying heavily = potential short opportunity (contrarian)
            signal_type = SignalType.SHORT
            confidence = 0.60  # Lower confidence for contrarian
        else:
            return None

        # Calculate position size
        position_size = self.calculate_position_size(whale_tx, confidence)

        # Get entry price (simplified)
        entry_price = whale_tx.value_usd / whale_tx.amount if whale_tx.amount > 0 else None

        if not entry_price:
            return None

        # Adjust entry price for reversal (wait for better price)
        if signal_type == SignalType.LONG:
            # For buying after whale sells, wait for 2% drop
            entry_price = entry_price * 0.98
        else:
            # For shorting after whale buys, wait for 2% pump
            entry_price = entry_price * 1.02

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
                "strategy_type": "reversal",
                "whale_action": whale_tx.transaction_type.value,
                "whale_wallet": whale_tx.wallet_address,
                "whale_value_usd": whale_tx.value_usd,
            },
        )

        # Validate signal
        if not self.validate_signal(signal):
            return None

        return signal

    def calculate_position_size(
        self, whale_tx: WhaleTransaction, confidence: float
    ) -> float:
        """Calculate position size for reversal trade"""

        # Smaller position for reversal (more risky)
        base_size = whale_tx.value_usd * self.position_ratio

        # Adjust by confidence
        adjusted_size = base_size * confidence

        # Cap at max position size
        return min(adjusted_size, self.config.max_position_size_usd)

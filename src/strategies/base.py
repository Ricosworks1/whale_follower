"""Base strategy class"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
from dataclasses import dataclass

from src.models.whale import WhaleTransaction
from src.models.trading import TradingSignal


@dataclass
class StrategyConfig:
    """Configuration for a strategy"""

    name: str
    enabled: bool = True
    min_confidence: float = 0.6
    max_position_size_usd: float = 5000.0
    use_stop_loss: bool = True
    use_take_profit: bool = True
    parameters: Dict[str, Any] = None

    def __post_init__(self) -> None:
        if self.parameters is None:
            self.parameters = {}


class BaseStrategy(ABC):
    """Base class for all trading strategies"""

    def __init__(self, config: StrategyConfig) -> None:
        self.config = config
        self.name = config.name

    @abstractmethod
    async def analyze(self, whale_tx: WhaleTransaction) -> Optional[TradingSignal]:
        """
        Analyze a whale transaction and generate a trading signal

        Args:
            whale_tx: The whale transaction to analyze

        Returns:
            TradingSignal if a trade should be made, None otherwise
        """
        pass

    @abstractmethod
    def calculate_position_size(
        self, whale_tx: WhaleTransaction, confidence: float
    ) -> float:
        """
        Calculate position size based on whale transaction and confidence

        Args:
            whale_tx: The whale transaction
            confidence: Confidence level (0.0 to 1.0)

        Returns:
            Position size in USD
        """
        pass

    def calculate_stop_loss(self, entry_price: float, signal_type: str) -> Optional[float]:
        """Calculate stop loss price"""
        if not self.config.use_stop_loss:
            return None

        # Default: 2% stop loss
        stop_loss_pct = self.config.parameters.get("stop_loss_percent", 2.0)

        if signal_type == "long":
            return entry_price * (1 - stop_loss_pct / 100)
        else:  # short
            return entry_price * (1 + stop_loss_pct / 100)

    def calculate_take_profit(self, entry_price: float, signal_type: str) -> Optional[float]:
        """Calculate take profit price"""
        if not self.config.use_take_profit:
            return None

        # Default: 5% take profit
        take_profit_pct = self.config.parameters.get("take_profit_percent", 5.0)

        if signal_type == "long":
            return entry_price * (1 + take_profit_pct / 100)
        else:  # short
            return entry_price * (1 - take_profit_pct / 100)

    def validate_signal(self, signal: TradingSignal) -> bool:
        """Validate a trading signal"""
        if signal.confidence < self.config.min_confidence:
            return False

        if (
            signal.position_size_usd
            and signal.position_size_usd > self.config.max_position_size_usd
        ):
            return False

        return True

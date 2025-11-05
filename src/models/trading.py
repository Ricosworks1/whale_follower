"""Trading data models"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class SignalType(Enum):
    """Type of trading signal"""

    LONG = "long"
    SHORT = "short"
    CLOSE_LONG = "close_long"
    CLOSE_SHORT = "close_short"


class OrderStatus(Enum):
    """Order status"""

    PENDING = "pending"
    PLACED = "placed"
    FILLED = "filled"
    PARTIALLY_FILLED = "partially_filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"
    FAILED = "failed"


class OrderType(Enum):
    """Order type"""

    MARKET = "market"
    LIMIT = "limit"
    STOP_LOSS = "stop_loss"
    TAKE_PROFIT = "take_profit"


@dataclass
class TradingSignal:
    """Represents a trading signal"""

    signal_id: str
    signal_type: SignalType
    symbol: str
    strategy_name: str
    confidence: float  # 0.0 to 1.0
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    position_size_usd: Optional[float] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    whale_tx_hash: Optional[str] = None

    def __str__(self) -> str:
        return (
            f"Signal {self.signal_type.value.upper()}: {self.symbol} "
            f"@ ${self.entry_price:.2f} "
            f"(Confidence: {self.confidence:.1%})"
        )


@dataclass
class Position:
    """Represents an open trading position"""

    position_id: str
    symbol: str
    side: SignalType  # LONG or SHORT
    entry_price: float
    quantity: float
    current_price: float
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    opened_at: datetime = field(default_factory=datetime.utcnow)
    unrealized_pnl: float = 0.0
    unrealized_pnl_percent: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def update_pnl(self, current_price: float) -> None:
        """Update P&L based on current price"""
        self.current_price = current_price

        if self.side == SignalType.LONG:
            self.unrealized_pnl = (current_price - self.entry_price) * self.quantity
            self.unrealized_pnl_percent = (
                (current_price - self.entry_price) / self.entry_price * 100
            )
        elif self.side == SignalType.SHORT:
            self.unrealized_pnl = (self.entry_price - current_price) * self.quantity
            self.unrealized_pnl_percent = (
                (self.entry_price - current_price) / self.entry_price * 100
            )

    def should_close(self) -> bool:
        """Check if position should be closed based on stop loss/take profit"""
        if self.stop_loss and self.current_price <= self.stop_loss:
            return True
        if self.take_profit and self.current_price >= self.take_profit:
            return True
        return False


@dataclass
class Order:
    """Represents a trading order"""

    order_id: str
    symbol: str
    order_type: OrderType
    side: SignalType
    quantity: float
    price: Optional[float] = None
    status: OrderStatus = OrderStatus.PENDING
    filled_quantity: float = 0.0
    average_fill_price: Optional[float] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    filled_at: Optional[datetime] = None
    exchange_order_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

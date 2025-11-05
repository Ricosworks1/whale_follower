"""Whale detection data models for Hyperliquid"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class TradeDirection(Enum):
    """Direction of trade"""

    LONG = "long"
    SHORT = "short"


class PositionSide(Enum):
    """Position side"""

    LONG = "long"
    SHORT = "short"
    CLOSED = "closed"


@dataclass
class WhaleTrade:
    """Represents a large trade on Hyperliquid"""

    trade_id: str
    wallet_address: str
    asset: str
    direction: TradeDirection
    size: float  # Contract size
    price: float
    value_usd: float
    timestamp: datetime
    is_liquidation: bool = False
    metadata: Optional[Dict[str, Any]] = None

    def __str__(self) -> str:
        direction_emoji = "🟢" if self.direction == TradeDirection.LONG else "🔴"
        liq_text = " [LIQUIDATION]" if self.is_liquidation else ""
        return (
            f"{direction_emoji} Whale {self.direction.value.upper()}: "
            f"{self.size:.4f} {self.asset} @ ${self.price:.2f} "
            f"(${self.value_usd:,.2f}){liq_text}"
        )


@dataclass
class WhalePosition:
    """Represents a whale's position on Hyperliquid"""

    wallet_address: str
    asset: str
    side: PositionSide
    size: float
    entry_price: float
    current_price: float
    unrealized_pnl: float
    leverage: float
    value_usd: float
    timestamp: datetime
    label: Optional[str] = None

    def __str__(self) -> str:
        pnl_emoji = "📈" if self.unrealized_pnl > 0 else "📉"
        return (
            f"{pnl_emoji} Position: {self.side.value.upper()} {self.size:.4f} {self.asset} "
            f"@ ${self.entry_price:.2f} | "
            f"P&L: ${self.unrealized_pnl:,.2f} | "
            f"Leverage: {self.leverage:.1f}x"
        )


@dataclass
class WhaleWallet:
    """Represents a tracked whale wallet on Hyperliquid"""

    address: str
    label: Optional[str] = None
    total_value_usd: float = 0.0
    total_pnl: float = 0.0
    trade_count: int = 0
    win_rate: float = 0.0
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    is_active: bool = True
    tags: list = None

    def __post_init__(self) -> None:
        if self.tags is None:
            self.tags = []

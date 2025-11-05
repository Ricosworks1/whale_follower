"""Whale detection data models"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class TransactionType(Enum):
    """Type of whale transaction"""

    BUY = "buy"
    SELL = "sell"
    TRANSFER = "transfer"
    SWAP = "swap"


class ChainType(Enum):
    """Blockchain type"""

    ETHEREUM = "ethereum"
    BSC = "bsc"
    POLYGON = "polygon"
    ARBITRUM = "arbitrum"
    OPTIMISM = "optimism"
    AVALANCHE = "avalanche"


@dataclass
class WhaleTransaction:
    """Represents a whale transaction"""

    tx_hash: str
    chain: ChainType
    wallet_address: str
    transaction_type: TransactionType
    token_symbol: str
    token_address: str
    amount: float
    value_usd: float
    timestamp: datetime
    from_address: str
    to_address: str
    gas_price: Optional[float] = None
    block_number: Optional[int] = None
    metadata: Optional[dict] = None

    def __str__(self) -> str:
        return (
            f"Whale {self.transaction_type.value.upper()}: "
            f"{self.amount:.2f} {self.token_symbol} "
            f"(${self.value_usd:,.2f}) on {self.chain.value}"
        )


@dataclass
class WhaleWallet:
    """Represents a tracked whale wallet"""

    address: str
    chain: ChainType
    label: Optional[str] = None
    total_value_usd: float = 0.0
    transaction_count: int = 0
    first_seen: Optional[datetime] = None
    last_seen: Optional[datetime] = None
    is_active: bool = True
    tags: list = None

    def __post_init__(self) -> None:
        if self.tags is None:
            self.tags = []

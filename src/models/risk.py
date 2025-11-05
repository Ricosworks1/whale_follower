"""Risk management data models"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, Dict, Any


class RiskLevel(Enum):
    """Risk level assessment"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class RiskAssessment:
    """Risk assessment for a trading signal"""

    assessment_id: str
    signal_id: str
    risk_level: RiskLevel
    approved: bool
    position_size_usd: float
    max_loss_usd: float
    max_loss_percent: float
    portfolio_risk_percent: float
    reasons: list = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_reason(self, reason: str) -> None:
        """Add a reason for the risk assessment"""
        self.reasons.append(reason)

    def __str__(self) -> str:
        status = "APPROVED" if self.approved else "REJECTED"
        return (
            f"Risk Assessment [{status}]: "
            f"Level={self.risk_level.value}, "
            f"Position=${self.position_size_usd:.2f}, "
            f"Max Loss={self.max_loss_percent:.1f}%"
        )

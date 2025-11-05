"""Risk Manager Agent - evaluates and limits trading risk"""

import uuid
from typing import Dict, List
from loguru import logger

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings
from src.models.trading import TradingSignal, Position, SignalType
from src.models.risk import RiskAssessment, RiskLevel


class RiskManagerAgent(Agent):
    """Manages risk for all trading activities"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="RiskManager", event_bus=event_bus, update_interval=settings.agent_update_interval
        )
        self.max_position_size_usd = settings.max_position_size_usd
        self.max_portfolio_risk_percent = settings.max_portfolio_risk_percent
        self.portfolio_value_usd = 100000.0  # Default, should be loaded from account
        self.open_positions: List[Position] = []
        self.pending_signals: List[Dict] = []

    async def initialize(self) -> None:
        """Initialize risk manager"""
        logger.info(f"Initializing {self.name} agent...")

        # Initialize risk parameters
        self.metrics.custom_metrics["max_position_size"] = self.max_position_size_usd
        self.metrics.custom_metrics["max_portfolio_risk"] = self.max_portfolio_risk_percent
        self.metrics.custom_metrics["current_portfolio_risk"] = 0.0
        self.metrics.custom_metrics["assessments_approved"] = 0
        self.metrics.custom_metrics["assessments_rejected"] = 0

        logger.info(
            f"{self.name} initialized. Max position: ${self.max_position_size_usd:,.0f}, "
            f"Max portfolio risk: {self.max_portfolio_risk_percent}%"
        )

    async def _subscribe_events(self) -> None:
        """Subscribe to trading signal events"""
        self.event_bus.subscribe(EventType.TRADING_SIGNAL, self.handle_event)
        self.event_bus.subscribe(EventType.POSITION_OPENED, self.handle_event)
        self.event_bus.subscribe(EventType.POSITION_CLOSED, self.handle_event)

    async def update(self) -> None:
        """Process pending signals and update risk metrics"""
        # Process pending signals
        for signal_data in self.pending_signals[:]:
            await self._assess_signal(signal_data)
            self.pending_signals.remove(signal_data)

        # Update current portfolio risk
        self._update_portfolio_risk()

    async def process_event(self, event: Event) -> None:
        """Process events"""
        if event.event_type == EventType.TRADING_SIGNAL:
            logger.info(f"Received trading signal for risk assessment")
            self.pending_signals.append(event.data["signal"])

        elif event.event_type == EventType.POSITION_OPENED:
            # Add to open positions
            position_data = event.data["position"]
            position = Position(
                position_id=position_data["position_id"],
                symbol=position_data["symbol"],
                side=SignalType(position_data["side"]),
                entry_price=position_data["entry_price"],
                quantity=position_data["quantity"],
                current_price=position_data["entry_price"],
                stop_loss=position_data.get("stop_loss"),
                take_profit=position_data.get("take_profit"),
            )
            self.open_positions.append(position)
            logger.info(f"Position opened: {position.symbol} ({len(self.open_positions)} total)")

        elif event.event_type == EventType.POSITION_CLOSED:
            # Remove from open positions
            position_id = event.data["position_id"]
            self.open_positions = [
                p for p in self.open_positions if p.position_id != position_id
            ]
            logger.info(
                f"Position closed: {position_id} ({len(self.open_positions)} remaining)"
            )

    async def _assess_signal(self, signal_data: Dict) -> None:
        """Assess risk for a trading signal"""
        try:
            # Create risk assessment
            assessment_id = str(uuid.uuid4())

            # Calculate risk metrics
            position_size_usd = signal_data["position_size_usd"]
            entry_price = signal_data["entry_price"]
            stop_loss = signal_data.get("stop_loss")

            # Calculate max loss
            if stop_loss:
                if signal_data["signal_type"] == "long":
                    max_loss_percent = ((entry_price - stop_loss) / entry_price) * 100
                else:  # short
                    max_loss_percent = ((stop_loss - entry_price) / entry_price) * 100

                max_loss_usd = position_size_usd * (max_loss_percent / 100)
            else:
                # No stop loss = assume 100% loss possible
                max_loss_percent = 100.0
                max_loss_usd = position_size_usd

            # Calculate portfolio risk
            portfolio_risk_percent = (max_loss_usd / self.portfolio_value_usd) * 100

            # Determine risk level
            if portfolio_risk_percent > 5.0:
                risk_level = RiskLevel.CRITICAL
            elif portfolio_risk_percent > 3.0:
                risk_level = RiskLevel.HIGH
            elif portfolio_risk_percent > 1.0:
                risk_level = RiskLevel.MEDIUM
            else:
                risk_level = RiskLevel.LOW

            # Create assessment
            assessment = RiskAssessment(
                assessment_id=assessment_id,
                signal_id=signal_data["signal_id"],
                risk_level=risk_level,
                approved=False,
                position_size_usd=position_size_usd,
                max_loss_usd=max_loss_usd,
                max_loss_percent=max_loss_percent,
                portfolio_risk_percent=portfolio_risk_percent,
            )

            # Evaluate approval criteria
            approved = True
            reasons = []

            # Check position size
            if position_size_usd > self.max_position_size_usd:
                approved = False
                reasons.append(
                    f"Position size ${position_size_usd:.0f} exceeds max "
                    f"${self.max_position_size_usd:.0f}"
                )

            # Check portfolio risk
            current_risk = self._calculate_current_portfolio_risk()
            total_risk = current_risk + portfolio_risk_percent

            if total_risk > self.max_portfolio_risk_percent:
                approved = False
                reasons.append(
                    f"Total portfolio risk {total_risk:.1f}% exceeds max "
                    f"{self.max_portfolio_risk_percent}%"
                )

            # Check if too many open positions
            if len(self.open_positions) >= 10:
                approved = False
                reasons.append(f"Too many open positions ({len(self.open_positions)})")

            # Check stop loss
            if not stop_loss:
                reasons.append("No stop loss defined (high risk)")
                if risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]:
                    approved = False

            assessment.approved = approved
            for reason in reasons:
                assessment.add_reason(reason)

            # Log assessment
            logger.info(f"Risk Assessment: {assessment}")

            # Update metrics
            if approved:
                self.metrics.custom_metrics["assessments_approved"] = (
                    self.metrics.custom_metrics.get("assessments_approved", 0) + 1
                )
            else:
                self.metrics.custom_metrics["assessments_rejected"] = (
                    self.metrics.custom_metrics.get("assessments_rejected", 0) + 1
                )

            # Publish risk assessment event
            event_type = EventType.RISK_APPROVED if approved else EventType.RISK_REJECTED

            await self.publish_event(
                Event(
                    event_type=event_type,
                    data={
                        "assessment": {
                            "assessment_id": assessment.assessment_id,
                            "signal_id": assessment.signal_id,
                            "approved": assessment.approved,
                            "risk_level": assessment.risk_level.value,
                            "position_size_usd": assessment.position_size_usd,
                            "max_loss_usd": assessment.max_loss_usd,
                            "max_loss_percent": assessment.max_loss_percent,
                            "portfolio_risk_percent": assessment.portfolio_risk_percent,
                            "reasons": assessment.reasons,
                        },
                        "original_signal": signal_data,
                    },
                    source=self.name,
                    priority=9,
                )
            )

        except Exception as e:
            logger.error(f"Error assessing signal risk: {e}")

    def _calculate_current_portfolio_risk(self) -> float:
        """Calculate current portfolio risk from open positions"""
        if not self.open_positions:
            return 0.0

        total_risk = 0.0

        for position in self.open_positions:
            if position.stop_loss:
                if position.side == SignalType.LONG:
                    loss_pct = (
                        (position.entry_price - position.stop_loss) / position.entry_price * 100
                    )
                else:
                    loss_pct = (
                        (position.stop_loss - position.entry_price) / position.entry_price * 100
                    )

                position_value = position.entry_price * position.quantity
                max_loss = position_value * (loss_pct / 100)
                total_risk += (max_loss / self.portfolio_value_usd) * 100

        return total_risk

    def _update_portfolio_risk(self) -> None:
        """Update portfolio risk metrics"""
        current_risk = self._calculate_current_portfolio_risk()
        self.metrics.custom_metrics["current_portfolio_risk"] = current_risk
        self.metrics.custom_metrics["open_positions"] = len(self.open_positions)

    async def cleanup(self) -> None:
        """Cleanup resources"""
        self.open_positions.clear()
        self.pending_signals.clear()
        logger.info(f"{self.name} cleaned up")

"""Specialized agents for whale following"""

from src.agents.whale_detector import WhaleDetectorAgent
from src.agents.strategy_analyzer import StrategyAnalyzerAgent
from src.agents.risk_manager import RiskManagerAgent
from src.agents.execution import ExecutionAgent
from src.agents.alerter import AlertAgent

__all__ = [
    "WhaleDetectorAgent",
    "StrategyAnalyzerAgent",
    "RiskManagerAgent",
    "ExecutionAgent",
    "AlertAgent",
]

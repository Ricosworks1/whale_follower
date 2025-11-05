"""Tests for trading strategies"""

import pytest
from datetime import datetime

from src.strategies.base import StrategyConfig
from src.strategies.copy_trading import CopyTradingStrategy
from src.strategies.reversal import ReversalStrategy
from src.strategies.smart_money import SmartMoneyFlowStrategy
from src.models.whale import WhaleTransaction, TransactionType, ChainType


@pytest.fixture
def whale_tx():
    """Create a sample whale transaction"""
    return WhaleTransaction(
        tx_hash="0x123456789",
        chain=ChainType.ETHEREUM,
        wallet_address="0xabc",
        transaction_type=TransactionType.BUY,
        token_symbol="ETH",
        token_address="0x0",
        amount=100.0,
        value_usd=200000.0,
        timestamp=datetime.utcnow(),
        from_address="0xabc",
        to_address="0xdef",
    )


@pytest.fixture
def copy_strategy():
    """Create copy trading strategy"""
    config = StrategyConfig(
        name="TestCopy",
        enabled=True,
        min_confidence=0.6,
        max_position_size_usd=5000.0,
        parameters={"follow_ratio": 0.01, "min_whale_size_usd": 100000.0},
    )
    return CopyTradingStrategy(config)


@pytest.mark.asyncio
async def test_copy_trading_strategy(copy_strategy, whale_tx):
    """Test copy trading strategy generates signals"""
    signal = await copy_strategy.analyze(whale_tx)

    assert signal is not None
    assert signal.symbol == "ETH"
    assert signal.confidence >= 0.6
    assert signal.position_size_usd > 0


@pytest.mark.asyncio
async def test_copy_trading_too_small(copy_strategy, whale_tx):
    """Test copy trading ignores small transactions"""
    whale_tx.value_usd = 50000.0  # Below min_whale_size_usd
    signal = await copy_strategy.analyze(whale_tx)

    assert signal is None


def test_strategy_position_sizing(copy_strategy, whale_tx):
    """Test position sizing calculation"""
    position_size = copy_strategy.calculate_position_size(whale_tx, confidence=0.7)

    # Should be follow_ratio (1%) of whale transaction, adjusted by confidence
    expected = whale_tx.value_usd * 0.01 * 0.7
    assert position_size == pytest.approx(expected)

    # Should not exceed max position size
    assert position_size <= copy_strategy.config.max_position_size_usd


@pytest.mark.asyncio
async def test_reversal_strategy():
    """Test reversal strategy"""
    config = StrategyConfig(
        name="TestReversal",
        enabled=True,
        parameters={"reversal_threshold_usd": 500000.0},
    )
    strategy = ReversalStrategy(config)

    # Large sell should generate long signal
    whale_tx = WhaleTransaction(
        tx_hash="0x123",
        chain=ChainType.ETHEREUM,
        wallet_address="0xabc",
        transaction_type=TransactionType.SELL,
        token_symbol="ETH",
        token_address="0x0",
        amount=300.0,
        value_usd=600000.0,
        timestamp=datetime.utcnow(),
        from_address="0xabc",
        to_address="0xdef",
    )

    signal = await strategy.analyze(whale_tx)

    assert signal is not None
    assert signal.signal_type.value == "long"  # Opposite of whale sell


@pytest.mark.asyncio
async def test_smart_money_flow():
    """Test smart money flow strategy"""
    config = StrategyConfig(
        name="TestSmartMoney",
        enabled=True,
        parameters={"lookback_minutes": 60, "flow_threshold": 1000000.0},
    )
    strategy = SmartMoneyFlowStrategy(config)

    # Simulate multiple buy transactions
    for i in range(3):
        whale_tx = WhaleTransaction(
            tx_hash=f"0x{i}",
            chain=ChainType.ETHEREUM,
            wallet_address="0xabc",
            transaction_type=TransactionType.BUY,
            token_symbol="ETH",
            token_address="0x0",
            amount=200.0,
            value_usd=500000.0,
            timestamp=datetime.utcnow(),
            from_address="0xabc",
            to_address="0xdef",
        )

        signal = await strategy.analyze(whale_tx)

    # After cumulative flow exceeds threshold, should generate signal
    assert signal is not None
    assert signal.signal_type.value == "long"  # Positive flow = bullish

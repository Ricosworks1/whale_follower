"""Whale Detection Agent - monitors blockchain for large transactions"""

import asyncio
from typing import List, Set, Optional
from datetime import datetime, timedelta
from loguru import logger
from web3 import Web3
from web3.exceptions import Web3Exception

from src.core.agent import Agent
from src.core.events import Event, EventBus, EventType
from src.config import settings
from src.models.whale import WhaleTransaction, WhaleWallet, TransactionType, ChainType


class WhaleDetectorAgent(Agent):
    """Detects and tracks whale transactions on blockchain"""

    def __init__(self, event_bus: EventBus) -> None:
        super().__init__(
            name="WhaleDetector",
            event_bus=event_bus,
            update_interval=settings.whale_detection_interval,
        )
        self.whale_threshold_usd = settings.whale_threshold_usd
        self.tracked_wallets: Set[str] = set()
        self.recent_transactions: List[WhaleTransaction] = []
        self.web3_connections: dict = {}
        self.last_block_checked: dict = {}

    async def initialize(self) -> None:
        """Initialize Web3 connections"""
        logger.info(f"Initializing {self.name} agent...")

        # Initialize Web3 connections for each chain
        if settings.ethereum_rpc_url:
            try:
                self.web3_connections[ChainType.ETHEREUM] = Web3(
                    Web3.HTTPProvider(settings.ethereum_rpc_url)
                )
                self.last_block_checked[ChainType.ETHEREUM] = (
                    self.web3_connections[ChainType.ETHEREUM].eth.block_number
                )
                logger.info("Connected to Ethereum")
            except Exception as e:
                logger.error(f"Failed to connect to Ethereum: {e}")

        if settings.bsc_rpc_url:
            try:
                self.web3_connections[ChainType.BSC] = Web3(
                    Web3.HTTPProvider(settings.bsc_rpc_url)
                )
                self.last_block_checked[ChainType.BSC] = (
                    self.web3_connections[ChainType.BSC].eth.block_number
                )
                logger.info("Connected to BSC")
            except Exception as e:
                logger.error(f"Failed to connect to BSC: {e}")

        if settings.polygon_rpc_url:
            try:
                self.web3_connections[ChainType.POLYGON] = Web3(
                    Web3.HTTPProvider(settings.polygon_rpc_url)
                )
                self.last_block_checked[ChainType.POLYGON] = (
                    self.web3_connections[ChainType.POLYGON].eth.block_number
                )
                logger.info("Connected to Polygon")
            except Exception as e:
                logger.error(f"Failed to connect to Polygon: {e}")

        # Load some well-known whale wallets (examples)
        self._load_known_whales()

        self.metrics.custom_metrics["whales_tracked"] = len(self.tracked_wallets)
        self.metrics.custom_metrics["chains_monitored"] = len(self.web3_connections)

        logger.info(
            f"{self.name} initialized. Monitoring {len(self.web3_connections)} chains, "
            f"tracking {len(self.tracked_wallets)} whale wallets"
        )

    async def update(self) -> None:
        """Scan for whale transactions"""
        for chain, web3 in self.web3_connections.items():
            try:
                await self._scan_chain(chain, web3)
            except Exception as e:
                logger.error(f"Error scanning {chain.value}: {e}")

    async def _scan_chain(self, chain: ChainType, web3: Web3) -> None:
        """Scan a specific chain for whale transactions"""
        try:
            current_block = web3.eth.block_number
            last_checked = self.last_block_checked.get(chain, current_block - 1)

            # Limit to scanning last 10 blocks to avoid overwhelming API
            start_block = max(last_checked + 1, current_block - 10)

            if start_block > current_block:
                return

            # Scan recent blocks
            for block_num in range(start_block, current_block + 1):
                block = web3.eth.get_block(block_num, full_transactions=True)

                for tx in block.transactions:
                    await self._analyze_transaction(chain, tx, web3)

            self.last_block_checked[chain] = current_block
            self.metrics.custom_metrics[f"last_block_{chain.value}"] = current_block

        except Web3Exception as e:
            logger.error(f"Web3 error scanning {chain.value}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error scanning {chain.value}: {e}")

    async def _analyze_transaction(self, chain: ChainType, tx: dict, web3: Web3) -> None:
        """Analyze a transaction to detect whale activity"""
        try:
            # Get transaction value in ETH/BNB/MATIC
            value_native = web3.from_wei(tx.value, "ether")

            # Simple heuristic: check if value is significant
            # In production, you'd want to:
            # 1. Get USD price of native token
            # 2. Decode token transfers from transaction logs
            # 3. Track DEX swaps and their values

            # For now, use a simple threshold (e.g., > 10 ETH)
            native_threshold = 10.0  # This should be adjusted based on current prices

            if value_native > native_threshold:
                # This might be a whale transaction
                whale_tx = WhaleTransaction(
                    tx_hash=tx.hash.hex(),
                    chain=chain,
                    wallet_address=tx["from"],
                    transaction_type=TransactionType.TRANSFER,
                    token_symbol=self._get_native_symbol(chain),
                    token_address="0x0000000000000000000000000000000000000000",  # Native token
                    amount=float(value_native),
                    value_usd=float(
                        value_native * 2000
                    ),  # Rough estimate, should use price oracle
                    timestamp=datetime.utcnow(),
                    from_address=tx["from"],
                    to_address=tx.get("to", ""),
                    gas_price=float(web3.from_wei(tx.gasPrice, "gwei")),
                    block_number=tx.blockNumber,
                )

                # Check if meets whale threshold
                if whale_tx.value_usd >= self.whale_threshold_usd:
                    await self._process_whale_transaction(whale_tx)

        except Exception as e:
            logger.debug(f"Error analyzing transaction: {e}")

    async def _process_whale_transaction(self, whale_tx: WhaleTransaction) -> None:
        """Process detected whale transaction"""
        # Add to recent transactions
        self.recent_transactions.append(whale_tx)

        # Keep only last 100 transactions
        if len(self.recent_transactions) > 100:
            self.recent_transactions = self.recent_transactions[-100:]

        # Track the wallet
        self.tracked_wallets.add(whale_tx.wallet_address)

        # Update metrics
        self.metrics.custom_metrics["total_whale_txs"] = (
            self.metrics.custom_metrics.get("total_whale_txs", 0) + 1
        )
        self.metrics.custom_metrics["total_volume_usd"] = (
            self.metrics.custom_metrics.get("total_volume_usd", 0) + whale_tx.value_usd
        )

        logger.info(f"🐋 Whale detected: {whale_tx}")

        # Publish whale detected event
        await self.publish_event(
            Event(
                event_type=EventType.WHALE_DETECTED,
                data={
                    "transaction": {
                        "tx_hash": whale_tx.tx_hash,
                        "chain": whale_tx.chain.value,
                        "type": whale_tx.transaction_type.value,
                        "token_symbol": whale_tx.token_symbol,
                        "amount": whale_tx.amount,
                        "value_usd": whale_tx.value_usd,
                        "wallet_address": whale_tx.wallet_address,
                        "from_address": whale_tx.from_address,
                        "to_address": whale_tx.to_address,
                        "timestamp": whale_tx.timestamp.isoformat(),
                    }
                },
                source=self.name,
                priority=8,
            )
        )

    def _get_native_symbol(self, chain: ChainType) -> str:
        """Get native token symbol for chain"""
        symbols = {
            ChainType.ETHEREUM: "ETH",
            ChainType.BSC: "BNB",
            ChainType.POLYGON: "MATIC",
            ChainType.ARBITRUM: "ETH",
            ChainType.OPTIMISM: "ETH",
            ChainType.AVALANCHE: "AVAX",
        }
        return symbols.get(chain, "UNKNOWN")

    def _load_known_whales(self) -> None:
        """Load known whale wallets to track"""
        # Example whale wallets (these are well-known addresses)
        known_whales = [
            "0x00000000219ab540356cBB839Cbe05303d7705Fa",  # Ethereum 2.0 deposit contract
            "0xBE0eB53F46cd790Cd13851d5EFf43D12404d33E8",  # Binance 8
            "0xF977814e90dA44bFA03b6295A0616a897441aceC",  # Binance 14
        ]
        self.tracked_wallets.update(known_whales)

    async def process_event(self, event: Event) -> None:
        """Process events (this agent mainly produces events)"""
        pass

    async def cleanup(self) -> None:
        """Cleanup resources"""
        self.web3_connections.clear()
        logger.info(f"{self.name} cleaned up")

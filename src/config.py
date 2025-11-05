"""Configuration management using Pydantic settings"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Blockchain RPC URLs
    ethereum_rpc_url: str = Field(default="", description="Ethereum RPC URL")
    bsc_rpc_url: str = Field(default="", description="BSC RPC URL")
    polygon_rpc_url: str = Field(default="", description="Polygon RPC URL")

    # Exchange API Keys
    binance_api_key: str = Field(default="", description="Binance API Key")
    binance_api_secret: str = Field(default="", description="Binance API Secret")
    coinbase_api_key: str = Field(default="", description="Coinbase API Key")
    coinbase_api_secret: str = Field(default="", description="Coinbase API Secret")

    # Notification Services
    telegram_bot_token: str = Field(default="", description="Telegram Bot Token")
    telegram_chat_id: str = Field(default="", description="Telegram Chat ID")
    discord_webhook_url: str = Field(default="", description="Discord Webhook URL")

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./whale_follower.db", description="Database URL"
    )
    redis_url: str = Field(default="redis://localhost:6379", description="Redis URL")

    # Trading Configuration
    whale_threshold_usd: float = Field(
        default=100000.0, description="Minimum transaction size to track (USD)"
    )
    max_position_size_usd: float = Field(
        default=10000.0, description="Maximum position size (USD)"
    )
    max_portfolio_risk_percent: float = Field(
        default=2.0, description="Maximum portfolio risk percentage"
    )
    enable_live_trading: bool = Field(default=False, description="Enable live trading")

    # Agent Configuration
    agent_update_interval: int = Field(default=5, description="Agent update interval (seconds)")
    whale_detection_interval: int = Field(
        default=10, description="Whale detection interval (seconds)"
    )
    strategy_evaluation_interval: int = Field(
        default=30, description="Strategy evaluation interval (seconds)"
    )

    # Logging
    log_level: str = Field(default="INFO", description="Logging level")
    log_file: str = Field(default="logs/whale_follower.log", description="Log file path")


# Global settings instance
settings = Settings()

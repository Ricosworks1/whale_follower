"""Configuration management using Pydantic settings"""

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import List


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Hyperliquid Configuration
    hyperliquid_api_url: str = Field(
        default="https://api.hyperliquid.xyz", description="Hyperliquid API URL"
    )
    hyperliquid_testnet: bool = Field(default=False, description="Use Hyperliquid testnet")

    # Telegram Configuration (REQUIRED)
    telegram_bot_token: str = Field(default="", description="Telegram Bot Token")
    telegram_chat_id: str = Field(default="", description="Telegram Chat ID")

    # Whale Detection Configuration
    whale_threshold_usd: float = Field(
        default=50000.0, description="Minimum trade size to track (USD)"
    )
    min_position_size_usd: float = Field(
        default=100000.0, description="Minimum position size to track (USD)"
    )
    track_top_traders: bool = Field(default=True, description="Track top traders")

    # Asset Filtering
    tracked_assets: str = Field(
        default="", description="Comma-separated list of assets to track (empty = all)"
    )

    # Known whale addresses
    whale_addresses: str = Field(
        default="", description="Comma-separated list of whale addresses to track"
    )

    # Update Intervals
    whale_detection_interval: int = Field(
        default=10, description="Whale detection interval (seconds)"
    )
    position_check_interval: int = Field(
        default=30, description="Position check interval (seconds)"
    )

    # Logging
    log_level: str = Field(default="INFO", description="Logging level")
    log_file: str = Field(default="logs/whale_signals.log", description="Log file path")

    @property
    def tracked_assets_list(self) -> List[str]:
        """Get tracked assets as a list"""
        if not self.tracked_assets:
            return []
        return [asset.strip() for asset in self.tracked_assets.split(",") if asset.strip()]

    @property
    def whale_addresses_list(self) -> List[str]:
        """Get whale addresses as a list"""
        if not self.whale_addresses:
            return []
        return [addr.strip() for addr in self.whale_addresses.split(",") if addr.strip()]


# Global settings instance
settings = Settings()

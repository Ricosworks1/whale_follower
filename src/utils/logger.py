"""Logging configuration"""

import sys
from pathlib import Path
from loguru import logger

from src.config import settings


def setup_logging() -> None:
    """Configure loguru logger"""

    # Remove default logger
    logger.remove()

    # Console logger with colors
    logger.add(
        sys.stdout,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> | <level>{message}</level>",
        level=settings.log_level,
        colorize=True,
    )

    # File logger
    log_file_path = Path(settings.log_file)
    log_file_path.parent.mkdir(parents=True, exist_ok=True)

    logger.add(
        settings.log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        level=settings.log_level,
        rotation="100 MB",
        retention="1 week",
        compression="zip",
    )

    logger.info(f"Logging configured. Level: {settings.log_level}")

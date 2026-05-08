import sys
from loguru import logger
from app.core.config import settings


def setup_logging():
    logger.remove()
    level = "DEBUG" if settings.DEBUG else "INFO"

    logger.add(
        sys.stdout,
        level=level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True,
    )

    logger.add(
        "logs/app.log",
        level="INFO",
        rotation="50 MB",
        retention="30 days",
        compression="zip",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
    )

    logger.add(
        "logs/trades.log",
        level="INFO",
        rotation="10 MB",
        retention="90 days",
        filter=lambda record: "TRADE" in record["message"] or record["extra"].get("trade"),
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}",
    )

    return logger

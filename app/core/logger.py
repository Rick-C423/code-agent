"""核心支撑模块：提供全局配置、日志和统一异常定义。"""

import sys

from loguru import logger


def configure_logging() -> None:
    """初始化 loguru 日志输出格式和级别。"""
    logger.remove()
    logger.add(
        sys.stderr,
        level="INFO",
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level}</level> | {message}",
    )

"""Centralized logging configuration for Web Scraping & AI Automation Studio."""

from __future__ import annotations

import logging
import queue
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
SCREENSHOTS_DIR = ASSETS_DIR / "screenshots"
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = OUTPUT_DIR / "logs"


def ensure_directories() -> None:
    """Create required assets and output directories if they do not exist."""
    for folder in (ASSETS_DIR, SCREENSHOTS_DIR, OUTPUT_DIR, LOGS_DIR):
        folder.mkdir(parents=True, exist_ok=True)


class QueueLogHandler(logging.Handler):
    """Thread-safe logging handler that pushes formatted records into a queue."""

    def __init__(self, log_queue: queue.Queue[str]) -> None:
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            self.log_queue.put(msg)
        except Exception:
            self.handleError(record)


def setup_logger(
    name: str = "WebScrapingStudio",
    log_queue: queue.Queue[str] | None = None,
) -> logging.Logger:
    """Configure and return the application logger writing to output/logs/."""
    ensure_directories()
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        log_file = LOGS_DIR / f"studio_{datetime.now().strftime('%Y%m%d')}.log"
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    if log_queue is not None and not any(
        isinstance(h, QueueLogHandler) for h in logger.handlers
    ):
        q_handler = QueueLogHandler(log_queue)
        q_handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | %(levelname)-8s | %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        logger.addHandler(q_handler)

    return logger

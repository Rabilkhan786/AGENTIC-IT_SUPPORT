"""Logging configuration helpers."""

import logging

from it_support.config.settings import PROJECT_ROOT, get_settings

LOG_FILE = PROJECT_ROOT / "logs" / "app.log"


def configure_logging() -> None:
    """Configure console and file logging for the application."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=get_settings().log_level,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
        ],
    )

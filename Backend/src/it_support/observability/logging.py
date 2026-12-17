"""Configure structured application logging with approved metadata fields."""

import json
import logging
import sys
from datetime import UTC, datetime

from it_support.config.settings import Settings


SAFE_FIELDS = ("request_id", "event", "status", "duration_ms")
HANDLER_NAME = "it-support-json"


class JsonFormatter(logging.Formatter):
    """Format application logs as structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        """Include approved log fields without recording raw messages."""
        fields = {
            name: getattr(record, name, None)
            for name in SAFE_FIELDS
        }

        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC)
                .isoformat()
                .replace("+00:00", "Z"),
                "level": record.levelname,
                "logger": record.name,
                **fields,
            }
        )


def configure_logging(settings: Settings) -> None:
    """Configure a reusable JSON logging handler for the application."""
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level)

    handler = next(
        (
            handler
            for handler in root_logger.handlers
            if handler.name == HANDLER_NAME
        ),
        None,
    )

    if handler is None:
        handler = logging.StreamHandler(sys.stdout)
        handler.set_name(HANDLER_NAME)
        root_logger.addHandler(handler)

    handler.setFormatter(JsonFormatter())
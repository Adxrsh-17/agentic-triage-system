"""Structured logging and correlation ID tracking with structlog."""

import contextvars
import logging
import sys
from typing import Any

# Context variable for correlating logs across async requests
request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="system")

try:
    import structlog

    def add_request_id(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
        """Processor adding current request ID to structlog event dictionary."""
        event_dict["request_id"] = request_id_ctx.get()
        return event_dict

    def setup_logging():
        """Configure structlog for JSON production logs and clear console format in development."""
        structlog.configure(
            processors=[
                structlog.contextvars.merge_contextvars,
                add_request_id,
                structlog.processors.add_log_level,
                structlog.processors.TimeStamper(fmt="iso"),
                structlog.dev.ConsoleRenderer() if sys.stdout.isatty() else structlog.processors.JSONRenderer(),
            ],
            wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
            context_class=dict,
            logger_factory=structlog.PrintLoggerFactory(),
            cache_logger_on_first_use=True,
        )

    setup_logging()
    logger = structlog.get_logger()
except ImportError:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    logger = logging.getLogger("triageflow")
